package ru.sloy.photo;

import jakarta.annotation.PreDestroy;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import tools.jackson.databind.JsonNode;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;

@RestController
class WorkshopController {
    private final Workshop workshop;
    private final java.util.concurrent.ExecutorService localPhoto = Executors.newSingleThreadExecutor(
            Thread.ofVirtual().name("sloy-relief").factory());

    WorkshopController(Workshop workshop) {
        this.workshop = workshop;
    }

    @GetMapping({"/", "/sign", "/upload", "/photo", "/privacy"})
    ResponseEntity<String> mainPage(HttpServletRequest request, @CookieValue(name = "lang", defaultValue = "ru") String lang) {
        String path = request.getRequestURI();
        return page(path.equals("/") ? "index" : path.substring(1), "", request, lang);
    }

    @GetMapping({"/upload/{token}", "/photo/{token}", "/o/{token}"})
    ResponseEntity<String> tokenPage(@PathVariable String token, HttpServletRequest request,
                                     @CookieValue(name = "lang", defaultValue = "ru") String lang) {
        String kind = request.getRequestURI().split("/")[1];
        return page(kind.equals("o") ? "order" : kind, token, request, lang);
    }

    private ResponseEntity<String> page(String kind, String token, HttpServletRequest request, String cookie) {
        String selected = request.getParameter("lang");
        String language = validLang(selected) ? selected : language(cookie);
        JsonNode view = workshop.call("page", Map.of(
                "name", kind, "token", token, "lang", language, "path", request.getRequestURI(),
                "fresh", "1".equals(request.getParameter("new"))));
        var response = ResponseEntity.status(view.path("status").asInt())
                .contentType(new MediaType("text", "html", java.nio.charset.StandardCharsets.UTF_8))
                .cacheControl(CacheControl.noStore());
        if (validLang(selected)) {
            response.header(HttpHeaders.SET_COOKIE, languageCookie(selected).toString());
        }
        return response.body(view.path("html").asText());
    }

    @GetMapping("/gallery/ninja-bust")
    ResponseEntity<String> galleryOrder(HttpServletRequest request,
                                         @CookieValue(name = "lang", defaultValue = "ru") String lang) {
        return page("gallery_order", "", request, lang);
    }

    @GetMapping("/api/gallery/ninja-bust")
    JsonNode galleryQuote(@RequestParam Map<String, String> params) {
        if (params.containsKey("x_mm") || params.containsKey("y_mm") || params.containsKey("z_mm")) {
            return workshop.call("gallery_model", Map.of("dimensions", List.of(
                    params.getOrDefault("x_mm", ""), params.getOrDefault("y_mm", ""), params.getOrDefault("z_mm", ""))));
        }
        return workshop.call("gallery_model", Map.of("height", params.getOrDefault("height_mm", "150")));
    }

    @GetMapping("/lang/{language:ru|en}")
    ResponseEntity<Void> switchLanguage(@PathVariable String language, HttpServletRequest request) {
        String path = "/";
        String referer = request.getHeader("Referer");
        if (referer != null) {
            try {
                String previous = URI.create(referer).getRawPath();
                if (previous != null && previous.startsWith("/") && !previous.startsWith("//")) {
                    path = previous;
                }
            } catch (IllegalArgumentException ignored) {
                // Return to the home page.
            }
        }
        return ResponseEntity.status(303).location(URI.create(path))
                .header(HttpHeaders.SET_COOKIE, languageCookie(language).toString()).build();
    }

    @PostMapping("/api/sign/preview")
    JsonNode preview(@RequestBody JsonNode data) {
        return workshop.call("preview", Map.of("data", object(data)));
    }

    @PostMapping("/api/upload")
    JsonNode upload(@RequestParam("model") MultipartFile model) throws IOException {
        return ingest("upload", model);
    }

    @PostMapping("/api/photo")
    JsonNode localPhoto(@RequestParam("photo") MultipartFile photo) throws IOException {
        JsonNode queued = ingest("photo", photo);
        String token = queued.path("token").asText();
        localPhoto.submit(() -> workshop.call("generate", Map.of("token", token)));
        return queued;
    }

    private JsonNode ingest(String kind, MultipartFile file) throws IOException {
        if (file.isEmpty()) {
            throw new Workshop.Problem(400, "Выберите файл.");
        }
        Path staged = Files.createTempFile("sloy-upload-", ".tmp");
        try {
            file.transferTo(staged);
            return workshop.call("ingest", Map.of("kind", kind, "staged", staged.toString(), "filename",
                    file.getOriginalFilename() == null ? "model.stl" : file.getOriginalFilename()));
        } finally {
            Files.deleteIfExists(staged);
        }
    }

    @GetMapping("/api/upload/{token}")
    JsonNode uploadQuote(@PathVariable String token, @RequestParam(defaultValue = "100") double scale,
                         @RequestParam(defaultValue = "1") int quantity) {
        return estimate("upload", token, scale, quantity);
    }

    @GetMapping("/api/photo/{token}")
    JsonNode photoQuote(@PathVariable String token, @RequestParam(name = "height_mm", defaultValue = "0") double size,
                        @RequestParam(defaultValue = "1") int quantity) {
        return estimate("photo", token, size, quantity);
    }

    private JsonNode estimate(String kind, String token, double size, int quantity) {
        if (!Double.isFinite(size)) {
            throw new Workshop.Problem(400, "Проверьте размер модели.");
        }
        return workshop.call("estimate", Map.of("kind", kind, "token", token, "size", size, "quantity", quantity));
    }

    @GetMapping("/files/{kind:preview|job|upload}/{name}")
    ResponseEntity<Resource> model(@PathVariable String kind, @PathVariable String name) {
        JsonNode result = workshop.call("file", Map.of("kind", kind, "name", name));
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("model/stl"))
                .body(new FileSystemResource(result.path("path").asText()));
    }

    @PostMapping("/api/order")
    JsonNode order(@RequestBody JsonNode data, @CookieValue(name = "lang", defaultValue = "ru") String lang) {
        return workshop.call("order", Map.of("data", object(data), "lang", language(lang)));
    }

    @GetMapping("/admin")
    ResponseEntity<String> adminList(@RequestHeader(name = "Authorization", defaultValue = "") String auth,
                                      @RequestParam(defaultValue = "") String status) {
        return html(workshop.call("admin", Map.of("action", "list", "auth", auth, "status", status)));
    }

    @GetMapping("/admin/o/{id}")
    ResponseEntity<String> adminOrder(@PathVariable int id,
                                       @RequestHeader(name = "Authorization", defaultValue = "") String auth) {
        return html(workshop.call("admin", Map.of("action", "view", "auth", auth, "oid", id)));
    }

    @PostMapping("/admin/o/{id}")
    ResponseEntity<Void> updateAdminOrder(@PathVariable int id, @RequestParam Map<String, String> fields,
                                          @RequestHeader(name = "Authorization", defaultValue = "") String auth) {
        workshop.call("admin", Map.of("action", "update", "auth", auth, "oid", id, "fields", fields));
        return ResponseEntity.status(303).location(URI.create("/admin/o/" + id)).build();
    }

    @GetMapping("/admin/file/{id}/{name}")
    ResponseEntity<Resource> orderFile(@PathVariable int id, @PathVariable String name,
                                        @RequestHeader(name = "Authorization", defaultValue = "") String auth) {
        JsonNode result = workshop.call("admin", Map.of("action", "file", "auth", auth, "oid", id, "name", name));
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_OCTET_STREAM).cacheControl(CacheControl.noStore())
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"order" + id + "_" + name + "\"")
                .body(new FileSystemResource(result.path("path").asText()));
    }

    private static ResponseEntity<String> html(JsonNode result) {
        return ResponseEntity.ok().contentType(new MediaType("text", "html", java.nio.charset.StandardCharsets.UTF_8))
                .cacheControl(CacheControl.noStore()).body(result.path("html").asText());
    }

    @ExceptionHandler(Workshop.Problem.class)
    ResponseEntity<Map<String, String>> problem(Workshop.Problem e) {
        var response = ResponseEntity.status(e.status);
        if (e.status == 401) {
            response.header(HttpHeaders.WWW_AUTHENTICATE, "Basic realm=\"admin\"");
        }
        return response.body(Map.of("error", e.getMessage()));
    }

    private static JsonNode object(JsonNode data) {
        if (!data.isObject()) {
            throw new Workshop.Problem(400, "Ожидается объект JSON.");
        }
        return data;
    }

    private static boolean validLang(String value) {
        return "ru".equals(value) || "en".equals(value);
    }

    private static String language(String value) {
        return "en".equals(value) ? "en" : "ru";
    }

    private static ResponseCookie languageCookie(String language) {
        return ResponseCookie.from("lang", language).path("/").sameSite("Lax").maxAge(365 * 86400).build();
    }

    @PreDestroy
    void stop() {
        localPhoto.shutdownNow();
    }
}
