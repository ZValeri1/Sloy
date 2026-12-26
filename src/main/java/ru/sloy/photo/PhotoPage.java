package ru.sloy.photo;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class PhotoPage {
    @GetMapping("/photo/meshy")
    String show() {
        return "forward:/meshy.html";
    }
}
