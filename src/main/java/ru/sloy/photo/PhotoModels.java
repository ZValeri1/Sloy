package ru.sloy.photo;

import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import javax.imageio.ImageIO;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.FileVisitResult;
import java.nio.file.SimpleFileVisitor;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Service
class PhotoModels {
    private static final Duration JOB_TIMEOUT = Duration.ofMinutes(30);
    private static final Duration RETENTION = Duration.ofHours(4);
    private final Map<UUID, Job> jobs = new ConcurrentHashMap<>();
    private final java.util.concurrent.ScheduledExecutorService executor = Executors.newScheduledThreadPool(3);
    private final MeshyClient meshy;
    private final boolean live;
    private final Path storage;

    PhotoModels(MeshyClient meshy, @Value("${sloy.meshy.enabled}") boolean enabled) throws IOException {
        this.meshy = meshy;
        this.live = enabled;
        storage = Files.createTempDirectory("sloy-models-");
    }

    boolean liveEnabled() {
        return live && meshy.configured();
    }

    synchronized View create(boolean demo, MultipartFile upload) throws IOException {
        if (!demo && !liveEnabled()) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Генерация Meshy не настроена.");
        }
        if (jobs.size() >= 16) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Хранилище заполнено. Попробуйте позже.");
        }
        if (!demo && jobs.values().stream().filter(job -> !job.demo && active(job.view.status())).count() >= 2) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Генератор занят. Попробуйте позже.");
        }
        Photo photo = upload == null && demo ? null : readPhoto(upload);
        Job job = new Job(demo);
        jobs.put(job.id, job);
        if (demo) {
            executor.schedule(() -> job.update("IN_PROGRESS", 55, null), 1, TimeUnit.SECONDS);
            executor.schedule(() -> job.update("SUCCEEDED", 100, null), 3, TimeUnit.SECONDS);
        } else {
            executor.execute(() -> {
                try {
                    var task = meshy.create(photo.bytes(), photo.contentType());
                    job.remoteId = task.data().path("id").asText();
                    if (job.remoteId.isBlank()) {
                        throw new IOException("Missing task id");
                    }
                    schedulePoll(job, task.retrySeconds());
                } catch (MeshyClient.Rejected e) {
                    fail(job, rejectionMessage(e.status));
                } catch (IOException | RuntimeException e) {
                    fail(job, "Не удалось подтвердить создание задачи в Meshy. Проверьте её в кабинете перед повторной отправкой.");
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
        }
        executor.schedule(() -> {
            jobs.remove(job.id);
            deleteFiles(storage.resolve(job.id.toString()));
        }, RETENTION.toHours(), TimeUnit.HOURS);
        return job.view;
    }

    View status(UUID id) {
        Job job = jobs.get(id);
        if (job == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Задача не найдена или срок хранения истёк.");
        }
        return job.view;
    }

    Resource model(UUID id, String format) {
        View result = status(id);
        if (!result.status().equals("SUCCEEDED")) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Файл ещё недоступен.");
        }
        return result.demo() ? new ClassPathResource("static/demo/rook." + format)
                : new FileSystemResource(storage.resolve(id.toString()).resolve("model." + format));
    }

    private void schedulePoll(Job job, int delay) {
        executor.schedule(() -> poll(job), delay, TimeUnit.SECONDS);
    }

    private void poll(Job job) {
        if (Instant.now().isAfter(job.deadline)) {
            fail(job, "Время ожидания истекло. Проверьте задачу в кабинете Meshy.");
            return;
        }
        try {
            var task = meshy.status(job.remoteId);
            var data = task.data();
            int progress = Math.clamp(data.path("progress").asInt(), 0, 100);
            String state = data.path("status").asText();
            switch (state) {
                case "PENDING", "IN_PROGRESS" -> {
                    job.update(state, progress, null);
                    schedulePoll(job, task.retrySeconds());
                }
                case "SUCCEEDED" -> {
                    job.update("SAVING", 100, null);
                    Path directory = Files.createDirectory(storage.resolve(job.id.toString()));
                    var urls = data.path("output").path("model_urls");
                    meshy.saveModel(urls.path("glb").asText(), directory.resolve("model.glb"));
                    meshy.saveModel(urls.path("stl").asText(), directory.resolve("model.stl"));
                    job.update("SUCCEEDED", 100, null);
                }
                case "FAILED" -> {
                    String code = data.path("task_error").path("code").asText();
                    String suffix = code.matches("[a-z0-9_]{1,60}") ? " (" + code + ")" : "";
                    fail(job, "Meshy не смог построить модель" + suffix + ". Попробуйте другое фото.");
                }
                case "CANCELED" -> job.update(state, progress, "Meshy отменил задачу.");
                default -> fail(job, "Meshy вернул неизвестный статус задачи.");
            }
        } catch (MeshyClient.Rejected e) {
            if (e.status == 429 || e.status >= 500) {
                retryPoll(job, e.retrySeconds);
            } else {
                fail(job, rejectionMessage(e.status));
            }
        } catch (IOException | RuntimeException e) {
            if (job.view.status().equals("SAVING")) {
                deleteFiles(storage.resolve(job.id.toString()));
                fail(job, "Не удалось сохранить GLB и STL. Ссылки Meshy могли истечь или файлы превышают лимит 64 МБ.");
            } else {
                retryPoll(job, 10);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private void retryPoll(Job job, int delay) {
        job.update(job.view.status(), job.view.progress(), "Meshy временно недоступен. Повторяем проверку статуса.");
        schedulePoll(job, delay);
    }

    private static boolean active(String status) {
        return switch (status) {
            case "PENDING", "IN_PROGRESS", "SAVING" -> true;
            default -> false;
        };
    }

    private static String rejectionMessage(int status) {
        return switch (status) {
            case 400 -> "Meshy отклонил изображение или параметры задачи.";
            case 401 -> "Meshy отклонил ключ API. Проверьте настройки сервера.";
            case 402 -> "Для генерации Meshy нужны доступные кредиты и подходящий тариф.";
            case 403 -> "Meshy запретил запрос. Проверьте изображение и доступ к API.";
            case 404 -> "Задача больше недоступна в Meshy.";
            case 429 -> "Достигнут лимит запросов Meshy. Повторите позже.";
            default -> "Ошибка Meshy (HTTP " + status + ").";
        };
    }

    private static void fail(Job job, String message) {
        job.update("FAILED", job.view.progress(), message);
    }

    private static Photo readPhoto(MultipartFile upload) throws IOException {
        if (upload == null || upload.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Выберите фотографию.");
        }
        if (upload.getSize() > 8 * 1024 * 1024) {
            throw new ResponseStatusException(HttpStatus.CONTENT_TOO_LARGE, "Лимит файла — 8 МБ.");
        }
        try (var source = upload.getInputStream(); var input = ImageIO.createImageInputStream(source)) {
            var readers = ImageIO.getImageReaders(input);
            if (!readers.hasNext()) {
                throw invalidPhoto();
            }
            var reader = readers.next();
            try {
                reader.setInput(input, true, true);
                String type = switch (reader.getFormatName()) {
                    case "JPEG", "jpeg" -> "image/jpeg";
                    case "PNG", "png" -> "image/png";
                    default -> throw invalidPhoto();
                };
                int width = reader.getWidth(0);
                int height = reader.getHeight(0);
                if (width < 32 || height < 32 || (long) width * height > 16_000_000) {
                    throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Нужно фото от 32 × 32 пикселей и до 16 Мп.");
                }
                reader.read(0).flush();
                return new Photo(upload.getBytes(), type);
            } finally {
                reader.dispose();
            }
        } catch (IOException e) {
            throw invalidPhoto();
        }
    }

    private static ResponseStatusException invalidPhoto() {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, "Загрузите читаемое изображение JPG или PNG.");
    }

    @PreDestroy
    void close() throws InterruptedException {
        executor.shutdownNow();
        if (executor.awaitTermination(3, TimeUnit.SECONDS)) {
            deleteFiles(storage);
        }
    }

    private static void deleteFiles(Path directory) {
        try {
            Files.walkFileTree(directory, new SimpleFileVisitor<>() {
                @Override
                public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) throws IOException {
                    Files.delete(file);
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult postVisitDirectory(Path dir, IOException error) throws IOException {
                    if (error != null) {
                        throw error;
                    }
                    Files.delete(dir);
                    return FileVisitResult.CONTINUE;
                }
            });
        } catch (IOException e) {
            if (Files.exists(directory)) {
                org.slf4j.LoggerFactory.getLogger(PhotoModels.class).warn("Не удалось очистить каталог моделей.", e);
            }
        }
    }

    private record Photo(byte[] bytes, String contentType) {}

    record View(UUID id, boolean demo, String status, int progress, String message, String glbUrl, String stlUrl) {}

    private static final class Job {
        final UUID id = UUID.randomUUID();
        final Instant deadline = Instant.now().plus(JOB_TIMEOUT);
        final boolean demo;
        volatile View view;
        String remoteId;

        Job(boolean demo) {
            this.demo = demo;
            update("PENDING", 0, null);
        }

        void update(String status, int progress, String message) {
            boolean ready = status.equals("SUCCEEDED");
            String base = "/api/models/" + id + "/model.";
            view = new View(id, demo, status, progress, message, ready ? base + "glb" : null, ready ? base + "stl" : null);
        }
    }
}
