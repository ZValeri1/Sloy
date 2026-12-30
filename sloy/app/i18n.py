"""Тексты интерфейса на русском и английском."""
from __future__ import annotations

LANGS = ("ru", "en")

T = {
    # общее
    "nav_photo": ("Фигурка по фото", "Figurine from a photo"),
    "nav_sign": ("Брелок или табличка", "Keychain or sign"),
    "nav_upload": ("Свой файл", "Your own file"),
    "lang_switch": ("English", "Русский"),
    "footer_note": ("Печатаем из PLA, PETG, TPU и ABS. Каждый заказ проверяем вручную до печати.",
                    "We print in PLA, PETG, TPU and ABS. Every order is checked by hand before printing."),
    "privacy": ("Обработка персональных данных", "Privacy"),
    "materials": ("Материалы", "Materials"),
    "gallery_title": ("Галерея работ", "Printed work"),
    "gallery_bust_title": ("Бюст ниндзя", "Ninja bust"),
    "gallery_bust_height": ("15 см", "15 cm"),
    "gallery_bust_full_alt": ("Напечатанный бюст ниндзя целиком", "Full view of the printed ninja bust"),
    "gallery_bust_detail_alt": ("Крупный план напечатанного бюста ниндзя", "Close-up of the printed ninja bust"),
    "gallery_detail": ("Крупный план", "Close-up"),
    "gallery_order_similar": ("Заказать похожее", "Order something similar"),
    "gallery_close_photo": ("Закрыть фото", "Close photo"),
    "gallery_order_same": ("Заказать такой же", "Order this model"),
    "gallery_close": ("Закрыть", "Close"),
    "gallery_continue": ("Продолжить к заказу", "Continue to order"),
    "gallery_back": ("Вернуться к галерее", "Back to the gallery"),
    "gallery_linked_sizes": ("Сохранять пропорции", "Keep proportions"),
    "gallery_reset_size": ("Сбросить размеры", "Reset dimensions"),
    "gallery_x": ("Ширина, мм", "Width, mm"),
    "gallery_y": ("Глубина, мм", "Depth, mm"),
    "gallery_z": ("Высота, мм", "Height, mm"),
    "gallery_model_loading": ("Загружаем модель…", "Loading the model…"),
    "gallery_preview_error": ("3D-превью сейчас недоступно.", "The 3D preview is currently unavailable."),
    "gallery_size_invalid": ("Укажите размер от 0,1 мм.", "Enter a dimension of at least 0.1 mm."),
    "gallery_size_too_large": ("Модель не помещается на печатный стол.", "The model does not fit the print bed."),
    "gallery_size_error": ("Не удалось рассчитать размер для заказа. Вернись к настройке бюста.",
                           "This size could not be quoted. Go back to the bust settings."),
    "gallery_order_error": ("Не удалось отправить заказ.", "The order could not be submitted."),
    "material": ("Материал печати", "Print material"),
    "material_intro": ("Выберите пластик под задачу — от фигурки до детали, которая должна гнуться.",
                       "Choose a filament for your project, from figurines to parts that need to bend."),
    "material_pro": ("Преимущество", "Advantage"),
    "material_con": ("Ограничение", "Limitation"),
    "material_quote": ("Оценка рассчитана по базовому тарифу. Наличие цвета и итоговую цену подтвердим перед печатью.",
                       "The estimate uses the base rate. We’ll confirm colour availability and the final price before printing."),
    "pla_title": ("Мелкие детали", "Fine detail"),
    "pla_pro": ("Хорошо передаёт мелкие надписи и рельеф. Подходит для фигурок, макетов и табличек.",
                "Captures small lettering and raised detail. Suits figurines, models and signs."),
    "pla_con": ("Может размягчаться на жаре, а при сильном ударе — треснуть.",
                "Can soften in heat and crack under a hard impact."),
    "petg_title": ("Стойкость к влаге", "Moisture resistance"),
    "petg_pro": ("Устойчив к влаге и брызгам. Подходит для держателей, контейнеров для хранения и повседневных деталей.",
                 "Resists moisture and splashes. Useful for holders, storage boxes and everyday parts."),
    "petg_con": ("При печати чаще остаются тонкие нити, а поддержки могут сниматься труднее.",
                 "Printing can leave fine strings, and supports can be harder to remove."),
    "tpu_title": ("Гибкость", "Flexibility"),
    "tpu_pro": ("Гнётся и возвращается к исходной форме. Подходит для чехлов, накладок и амортизирующих деталей.",
                "Bends and springs back into shape. Useful for cases, pads and cushioning parts."),
    "tpu_con": ("Печатается медленнее. Мягкость зависит от марки пластика и толщины детали.",
                "Prints more slowly. Softness depends on the filament grade and part thickness."),
    "abs_title": ("Стойкость к нагреву", "Heat resistance"),
    "abs_pro": ("Лучше переносит нагрев, чем обычный PLA. Подходит для технических корпусов и деталей рядом с источником тепла.",
                "Handles heat better than standard PLA. Useful for technical housings and parts near a heat source."),
    "abs_con": ("При остывании даёт усадку. Длинные плоские детали могут покоробиться.",
                "Shrinks as it cools. Long, flat parts can warp."),

    # главная
    "studio_title": ("3D-печать", "3D printing"),
    "studio_title_accent": ("на заказ", "to order"),
    "workshop_alt": ("Терракотовый брелок и ребристый образец на столе 3D-принтера.",
                     "A terracotta keychain and a ribbed test piece on a 3D printer bed."),
    "workshop_caption": ("Фактура послойной печати · иллюстрация",
                         "Layered print texture · illustration"),
    "table_hero_title": ("3D-печать на заказ", "Custom 3D printing"),
    "table_hero_sub": ("Напечатаем вашу модель, соберём фигурку по фото или сделаем брелок с надписью.",
                       "Print your model, make a figurine from a photo or design a custom keychain."),
    "table_cta_stl": ("Напечатать свой STL", "Print my STL"),
    "table_cta_photo": ("Сделать фигурку по фото", "Make a figurine from a photo"),
    "table_cta_materials": ("Сравнить материалы", "Compare materials"),
    "table_title": ("Печатный стол", "Print bed"),
    "table_model": ("Брелок «Слой»", "Sloy keychain"),
    "table_layers": ("Слой печати", "Print layer"),
    "table_layer_number": ("Слой {layer} из {total}", "Layer {layer} of {total}"),
    "table_controls_hint": ("Поверните брелок перетаскиванием или стрелками на клавиатуре.",
                            "Drag or use the arrow keys to rotate the keychain."),
    "table_loading": ("Загружаем брелок…", "Loading the keychain…"),
    "table_unavailable": ("Для просмотра печатного стола нужен WebGL 2.",
                          "WebGL 2 is required to view the print bed."),
    "table_reset": ("Вернуть ракурс", "Reset view"),
    "hero_title": ("Фигурки, брелоки и таблички на 3D‑принтере",
                   "Figurines, keychains and signs, 3D-printed to order"),
    "hero_sub": ("Соберите изделие прямо здесь: сразу видно, как оно будет выглядеть и сколько стоит. "
                 "Регистрация не нужна — оставьте телефон или почту, остальное обсудим.",
                 "Put it together right here and see how it looks and what it costs. "
                 "No sign-up: leave a phone number or email and we take it from there."),
    "paths_title": ("С чего начать", "Where to start"),
    "path_photo_d": ("Загрузите фото предмета, игрушки или персонажа, которого вы придумали сами. "
                     "Нейросеть построит объёмную модель, мы её напечатаем.",
                     "Upload a photo of an object, a toy or a character you made up. "
                     "A neural network builds a 3D model, and we print it."),
    "path_sign_d": ("Имя на брелоке, номер квартиры, табличка на дверь. До четырёх цветов "
                    "в одном изделии.",
                    "A name on a keychain, a flat number, a door sign. Up to four colours "
                    "in one piece."),
    "path_upload_d": ("Уже есть STL? Загрузите его — посчитаем цену и подскажем, если модель "
                      "не напечатается как есть.",
                      "Already have an STL? Upload it: we'll quote it and tell you if it "
                      "won't print as it is."),
    "path_photo_btn": ("Загрузить фото", "Upload a photo"),
    "path_sign_btn": ("Собрать надпись", "Make a name piece"),
    "path_upload_btn": ("Загрузить STL", "Upload an STL"),
    "steps_title": ("Как проходит заказ", "How ordering works"),
    "step1": ("Соберите изделие и посмотрите цену", "Make your piece and see the price"),
    "step2": ("Оставьте телефон или почту и пункт выдачи", "Leave a phone or email and a pickup point"),
    "step3": ("Мы проверим модель и подтвердим цену — оплата после подтверждения",
              "We check the model and confirm the price; you pay after that"),
    "step4": ("Печатаем 1–3 дня и отправляем в пункт выдачи",
              "We print in 1–3 days and send it to the pickup point"),
    "price_title": ("Из чего складывается цена", "What the price is made of"),
    "price_text": ("Подготовка позиции {setup} {cur}, пластик {ppg} {cur} за грамм, работа принтера "
                   "{pph} {cur} в час. От 10 штук — скидка 10 %, от 30 — 20 %. "
                   "Доставка — по тарифу службы, оплачивается при получении.",
                   "Setup {setup} {cur} per item, plastic {ppg} {cur} per gram, printer time "
                   "{pph} {cur} per hour. 10+ pieces: 10% off, 30+: 20% off. "
                   "Delivery is at the carrier's rate, paid on receipt."),

    # конструктор
    "sign_title": ("Брелок или табличка с надписью", "Keychain or sign with text"),
    "kind": ("Что делаем", "What to make"),
    "kind_keychain": ("Брелок", "Keychain"),
    "kind_sign": ("Табличка", "Sign"),
    "line1": ("Надпись", "Text"),
    "line2": ("Вторая строка (необязательно)", "Second line (optional)"),
    "font": ("Шрифт", "Font"),
    "letter_mm": ("Высота букв, мм", "Letter height, mm"),
    "shape": ("Форма", "Shape"),
    "shape_rounded": ("Скруглённая", "Rounded"),
    "shape_rect": ("Прямоугольная", "Rectangle"),
    "shape_pill": ("Овальная", "Pill"),
    "style": ("Надпись", "Lettering"),
    "style_raised": ("Выпуклая", "Raised"),
    "style_flush": ("Вровень с основой", "Flush"),
    "border_mm": ("Рамка, мм (0 — без рамки)", "Border, mm (0 for none)"),
    "colors": ("Цвета", "Colours"),
    "color_base": ("Основа", "Base"),
    "color_text": ("Надпись", "Text"),
    "color_text2": ("Вторая строка", "Second line"),
    "color_border": ("Рамка", "Border"),
    "colors_hint": ("В одном изделии — не больше {n} цветов.", "No more than {n} colours per piece."),
    "quantity": ("Количество, шт.", "Quantity"),
    "size": ("Размер", "Size"),
    "weight": ("Вес", "Weight"),
    "print_time": ("Печать", "Print time"),
    "price_total": ("Цена", "Price"),
    "per_piece": ("за штуку", "per piece"),
    "price_note": ("Предварительная цена. Окончательную подтвердим после проверки модели.",
                   "Preliminary price. We confirm the final one after checking the model."),
    "warn_thin_strokes": ("Тонкие линии в буквах могут не пропечататься. Увеличьте высоту букв "
                          "или выберите жирный шрифт.",
                          "Thin strokes may not print. Make the letters taller or pick the bold font."),
    "warn_too_big": ("Изделие больше стола принтера (20×20 см). Уменьшите буквы или текст.",
                     "The piece is bigger than the print bed (20×20 cm). Use smaller letters or less text."),
    "warn_empty_text": ("Введите надпись.", "Enter the text."),
    "to_order": ("Оформить заказ", "Place an order"),
    "updating": ("Обновляю модель…", "Updating the model…"),

    # фото
    "photo_title": ("Фигурка по фото", "Figurine from a photo"),
    "photo_tips": ("Лучше всего получается один предмет целиком, на простом фоне, при ровном свете. "
                   "Людей и чужих персонажей (из мультфильмов, игр, аниме) не печатаем.",
                   "Works best with one whole object on a plain background in even light. "
                   "We don't print people or other people's characters (from cartoons, games, anime)."),
    "photo_pick": ("Выбрать фото", "Choose a photo"),
    "photo_height": ("Размер фигурки, мм", "Figurine size, mm"),
    "photo_color": ("Цвет", "Colour"),
    "photo_start": ("Построить модель", "Build the model"),
    "photo_queued": ("В очереди. Перед вами: {n}.", "Queued. Ahead of you: {n}."),
    "photo_running": ("Строю модель. Обычно это занимает 1–5 минут — можно не закрывать страницу.",
                      "Building the model. It usually takes 1–5 minutes; keep this page open."),
    "photo_failed": ("Не получилось построить модель: {e}. Попробуйте другое фото.",
                     "Couldn't build the model: {e}. Try another photo."),
    "photo_done": ("Модель готова. Покрутите её мышкой или пальцем.",
                   "The model is ready. Drag to rotate it."),
    "photo_link": ("Ссылка на эту модель", "Link to this model"),

    # загрузка
    "upload_title": ("Своя модель", "Your own model"),
    "upload_pick": ("Выбрать STL-файл", "Choose an STL file"),
    "upload_hint": ("До 50 МБ. Другие форматы (3MF, OBJ, STEP) пришлите в мессенджер — посчитаем вручную.",
                    "Up to 50 MB. Send other formats (3MF, OBJ, STEP) by messenger and we'll quote by hand."),
    "scale": ("Масштаб, %", "Scale, %"),
    "upload_not_watertight": ("Модель не замкнута (есть дыры). Скорее всего починим, но проверим вручную.",
                              "The model isn't closed (it has holes). We can probably fix it, but will check by hand."),
    "upload_too_big": ("При этом масштабе модель не помещается на стол 22×22×22 см.",
                       "At this scale the model doesn't fit the 22×22×22 cm bed."),

    # форма заказа
    "order_title": ("Контакты и доставка", "Contacts and delivery"),
    "name": ("Как к вам обращаться", "Your name"),
    "phone": ("Телефон", "Phone"),
    "email": ("Почта", "Email"),
    "telegram": ("Telegram (необязательно)", "Telegram (optional)"),
    "contact_hint": ("Нужен телефон или почта — что удобнее.", "We need a phone number or an email, whichever suits you."),
    "delivery": ("Доставка", "Delivery"),
    "city": ("Город", "City"),
    "point": ("Адрес пункта выдачи", "Pickup point address"),
    "comment": ("Комментарий", "Comment"),
    "consent": ("Согласен на обработку моих данных для выполнения заказа",
                "I agree to my data being used to fulfil the order"),
    "send_order": ("Отправить заказ", "Send the order"),
    "err_contact": ("Укажите телефон или почту.", "Enter a phone number or an email."),
    "err_consent": ("Нужно согласие на обработку данных.", "Please agree to the data processing."),
    "err_generic": ("Не получилось отправить заказ. Попробуйте ещё раз.", "Couldn't send the order. Try again."),

    # статус заказа
    "order_page_title": ("Заказ №{id}", "Order #{id}"),
    "order_thanks": ("Заказ принят. Мы свяжемся с вами, чтобы подтвердить цену. Сохраните ссылку на эту "
                     "страницу — здесь виден статус.",
                     "Order received. We'll contact you to confirm the price. Keep the link to this "
                     "page: the status shows up here."),
    "status": ("Статус", "Status"),
    "st_new": ("Принят", "Received"),
    "st_confirmed": ("Цена подтверждена", "Price confirmed"),
    "st_printing": ("Печатается", "Printing"),
    "st_shipped": ("Отправлен", "Shipped"),
    "st_done": ("Получен", "Delivered"),
    "st_cancelled": ("Отменён", "Cancelled"),
    "final_price": ("Подтверждённая цена", "Confirmed price"),
    "est_price": ("Предварительная цена", "Preliminary price"),
    "not_found": ("Такой страницы нет. Проверьте ссылку.", "This page doesn't exist. Check the link."),
}


def t(key: str, lang: str, **kw) -> str:
    pair = T.get(key)
    if pair is None:
        return key
    s = pair[1] if lang == "en" else pair[0]
    return s.format(**kw) if kw else s


def js_strings(lang: str, keys: list[str]) -> dict:
    return {k: t(k, lang) for k in keys}
