package ru.sloy.photo;

import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api")
class PhotoController {
    private final PhotoModels models;

    PhotoController(PhotoModels models) {
        this.models = models;
    }

    @GetMapping("/config")
    Map<String, Boolean> config() {
        return Map.of("liveEnabled", models.liveEnabled());
    }

    @PostMapping(value = "/models", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.ACCEPTED)
    PhotoModels.View create(@RequestParam boolean demo, @RequestParam(required = false) MultipartFile photo,
                            @RequestHeader(name = "X-Sloy-Client", required = false) String client)
            throws IOException {
        if (!demo && !"photo".equals(client)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Запустите генерацию со страницы прототипа.");
        }
        return models.create(demo, photo);
    }

    @GetMapping("/models/{id}")
    ResponseEntity<PhotoModels.View> status(@PathVariable UUID id) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(models.status(id));
    }

    @GetMapping("/models/{id}/model.{format:glb|stl}")
    ResponseEntity<Resource> model(@PathVariable UUID id, @PathVariable String format) {
        Resource file = models.model(id, format);
        var response = ResponseEntity.ok().cacheControl(CacheControl.noStore());
        if (format.equals("stl")) {
            response.header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"sloy-model.stl\"");
        }
        return response.contentType(MediaType.parseMediaType(format.equals("glb") ? "model/gltf-binary" : "model/stl"))
                .body(file);
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> problem(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("message", e.getReason()));
    }

}

@RestControllerAdvice
class UploadErrors {
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<Map<String, String>> tooLarge() {
        return ResponseEntity.status(HttpStatus.CONTENT_TOO_LARGE).body(Map.of("message", "Лимит запроса — 50 МБ."));
    }
}
