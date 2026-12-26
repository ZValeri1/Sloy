package ru.sloy.photo;

import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Base64;
import java.util.List;
import java.util.Map;

@Component
class MeshyClient {
    private static final String API = "https://api.meshy.ai/openapi/v2/";
    private static final int MAX_MODEL_BYTES = 64 * 1024 * 1024;
    private final JsonMapper json;
    private final String environmentKey = System.getenv().getOrDefault("MESHY_API_KEY", "").strip();
    private final String keyFile = System.getenv().getOrDefault("MESHY_API_KEY_FILE", "");
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(8)).build();

    MeshyClient(JsonMapper json) {
        this.json = json;
    }

    boolean configured() {
        return !key().isBlank();
    }

    private String key() {
        if (keyFile.isBlank()) {
            return environmentKey;
        }
        try (var source = Files.newInputStream(Path.of(keyFile))) {
            byte[] bytes = source.readNBytes(4097);
            return bytes.length <= 4096 ? new String(bytes, java.nio.charset.StandardCharsets.UTF_8).strip() : "";
        } catch (IOException e) {
            return "";
        }
    }

    Task create(byte[] photo, String contentType) throws IOException, InterruptedException {
        var body = Map.of(
                "image_url", "data:" + contentType + ";base64," + Base64.getEncoder().encodeToString(photo),
                "should_texture", false,
                "moderation", true,
                "should_remesh", true,
                "target_formats", List.of("glb", "stl"));
        return send(request("image-to-3d").header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(json.writeValueAsBytes(body))).build());
    }

    Task status(String id) throws IOException, InterruptedException {
        if (!id.matches("[A-Za-z0-9_-]{1,100}")) {
            throw new IOException("Invalid Meshy task id");
        }
        return send(request("tasks/" + id).GET().build());
    }

    private HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(URI.create(API + path))
                .timeout(Duration.ofSeconds(30)).header("Authorization", "Bearer " + key());
    }

    private Task send(HttpRequest request) throws IOException, InterruptedException {
        var response = http.send(request, HttpResponse.BodyHandlers.ofInputStream());
        int delay = response.headers().firstValueAsLong("Retry-After")
                .stream().mapToInt(value -> (int) Math.clamp(value, 1, 300)).findFirst().orElse(5);
        try (InputStream input = response.body()) {
            if (response.statusCode() >= 300) {
                throw new Rejected(response.statusCode(), delay);
            }
            byte[] body = input.readNBytes(1024 * 1024 + 1);
            if (body.length > 1024 * 1024) {
                throw new IOException("Meshy response is too large");
            }
            return new Task(json.readTree(body), delay);
        }
    }

    void saveModel(String url, Path file) throws IOException {
        URI uri = URI.create(url);
        String host = uri.getHost();
        if (!"https".equals(uri.getScheme()) || host == null || uri.getRawUserInfo() != null ||
                (uri.getPort() != -1 && uri.getPort() != 443) ||
                !(host.equals("assets.meshy.ai") || host.equals("cdn.meshy.ai"))) {
            throw new IOException("Unexpected asset host");
        }
        var connection = (javax.net.ssl.HttpsURLConnection) uri.toURL().openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(8_000);
        connection.setReadTimeout(15_000);
        try {
            if (connection.getResponseCode() != 200 || connection.getContentLengthLong() > MAX_MODEL_BYTES) {
                throw new IOException("Meshy asset unavailable");
            }
            try (var source = connection.getInputStream(); var target = Files.newOutputStream(file)) {
                byte[] buffer = new byte[64 * 1024];
                int total = 0;
                long deadline = System.nanoTime() + Duration.ofMinutes(2).toNanos();
                for (int count; (count = source.read(buffer)) != -1; ) {
                    total += count;
                    if (total > MAX_MODEL_BYTES || System.nanoTime() > deadline) {
                        throw new IOException("Meshy asset exceeded download limits");
                    }
                    target.write(buffer, 0, count);
                }
                if (total == 0) {
                    throw new IOException("Empty Meshy asset");
                }
            }
        } finally {
            connection.disconnect();
        }
    }

    record Task(JsonNode data, int retrySeconds) {}

    static final class Rejected extends IOException {
        final int status;
        final int retrySeconds;

        Rejected(int status, int retrySeconds) {
            this.status = status;
            this.retrySeconds = retrySeconds;
        }
    }
}
