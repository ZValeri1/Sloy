package ru.sloy.photo;

import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Component
class Workshop {
    private final JsonMapper json;
    private final Path directory;
    private final String interpreter;
    private final java.util.concurrent.ScheduledExecutorService watchdog =
            Executors.newSingleThreadScheduledExecutor(Thread.ofVirtual().factory());
    private volatile Process worker;
    private BufferedWriter commands;
    private BufferedReader results;

    Workshop(JsonMapper json, @Value("${sloy.geometry.directory}") String root,
             @Value("${sloy.geometry.python}") String configuredInterpreter) {
        this.json = json;
        directory = Path.of(root).toAbsolutePath().normalize();
        Path windows = directory.resolve(".venv/Scripts/python.exe");
        Path posix = directory.resolve(".venv/bin/python");
        interpreter = !configuredInterpreter.isBlank() ? configuredInterpreter :
                Files.isRegularFile(windows) ? windows.toString() :
                        Files.isRegularFile(posix) ? posix.toString() : "python";
    }

    synchronized JsonNode call(String operation, Map<String, ?> arguments) {
        try {
            if (worker == null || !worker.isAlive()) {
                var command = new ProcessBuilder(interpreter, "-X", "utf8", "-u", "-m", "app.spring_bridge");
                command.directory(directory.toFile()).redirectError(ProcessBuilder.Redirect.INHERIT);
                command.environment().remove("MESHY_API_KEY");
                command.environment().remove("MESHY_API_KEY_FILE");
                command.environment().put("SLOY_MATERIAL_PICKER", "1");
                command.environment().put("SLOY_PRINT_TABLE", "1");
                command.environment().put("SLOY_STUDIO_THEME", "1");
                worker = command.start();
                commands = worker.outputWriter(StandardCharsets.UTF_8);
                results = worker.inputReader(StandardCharsets.UTF_8);
            }
            Process running = worker;
            var timeout = watchdog.schedule(running::destroyForcibly, 90, TimeUnit.SECONDS);
            try {
                commands.write(json.writeValueAsString(Map.of("op", operation, "args", arguments)));
                commands.newLine();
                commands.flush();
                String line = results.readLine();
                if (line == null) {
                    throw new IOException("Geometry process ended");
                }
                JsonNode reply = json.readTree(line);
                if (reply.has("error")) {
                    String message = reply.path("error").asText();
                    throw new Problem(reply.path("status").asInt(500), message.isBlank() ? "Ресурс не найден." : message);
                }
                return reply.path("result");
            } finally {
                timeout.cancel(false);
            }
        } catch (IOException | tools.jackson.core.JacksonException e) {
            if (worker != null) {
                worker.destroyForcibly();
                worker = null;
            }
            throw new Problem(503, "Модуль подготовки моделей недоступен. Проверьте запуск Python и его зависимости.");
        }
    }

    @PreDestroy
    void stop() {
        watchdog.shutdownNow();
        Process running = worker;
        if (running != null) {
            running.destroy();
        }
    }

    static final class Problem extends RuntimeException {
        final int status;
        Problem(int status, String message) {
            super(message);
            this.status = status;
        }
    }
}
