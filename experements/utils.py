import io

import requests
from PIL import Image

from typing import List, Dict, Optional
from pptx import Presentation as PPTX
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
import io
import os


class GPTunnelClient:
    def __init__(self, api_key: str, base_url: str = "https://gptunnel.ru/v1/media"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json"
        }

    def create(self, model: str, prompt: str, ar: Optional[str] = None, images: Optional[list] = None) -> dict:
        """
        Создаёт задачу генерации изображения.
        Возвращает словарь с id задачи и статусом.
        """
        payload = {
            "model": model,
            "prompt": prompt
        }
        if ar:
            payload["ar"] = ar
        if images:
            payload["images"] = images

        url = f"{self.base_url}/create"
        resp = requests.post(url, headers=self.headers, json=payload)
        resp.raise_for_status()
        return resp.json()

    def result(self, task_id: str) -> dict:
        """
        Получает результат по task_id.
        Возвращает json с url картинки (если статус done).
        """
        url = f"{self.base_url}/result"
        payload = {"task_id": task_id}
        resp = requests.post(url, headers=self.headers, json=payload)
        resp.raise_for_status()
        return resp.json()

    def get_img(self, url: str) -> Image:
        """Пол"""
        resp = requests.get(url)
        resp.raise_for_status()

        # открываем как изображение
        return Image.open(io.BytesIO(resp.content))



def _pil_to_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    """Сериализует PIL.Image в bytes (PNG по умолчанию)."""
    buff = io.BytesIO()
    img.save(buff, format=fmt)
    return buff.getvalue()


def _add_slide_with_layout(
        prs: PPTX,
        title: str,
        text: str,
        pil_img: Image.Image,
        slide_width_in: float = 13.33,  # 16:9
        slide_height_in: float = 7.5,
        left_col_ratio: float = 0.55,  # доля ширины под текст
        gap_in: float = 0.3,  # зазор между колонками
        margins_in: float = 0.5,  # поля по краям
        title_height_in: float = 0.9,  # высота полосы заголовка
        title_font_size_pt: int = 32,
        text_font_size_pt: int = 18,
        padding_top: float = 0.9,
):
    """Добавляет один слайд: заголовок, текст слева, картинка справа (вписанная по пропорциям)."""
    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    slide_w = prs.slide_width
    slide_h = prs.slide_height

    # Заголовок
    title_box = slide.shapes.add_textbox(
        left=Inches(margins_in),
        top=Inches(padding_top),
        width=slide_w - Inches(2 * margins_in),
        height=Inches(title_height_in - 0.2),

    )
    tf_title = title_box.text_frame
    tf_title.clear()
    p = tf_title.paragraphs[0]
    run = p.add_run()
    run.text = title or ""
    run.font.size = Pt(title_font_size_pt)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
    p.alignment = PP_ALIGN.LEFT

    # Рабочая область
    content_top = Inches(title_height_in + padding_top + 0.1)
    content_height = slide_h - content_top - Inches(0.3)

    # Ширины колонок (в дюймах)
    total_width_in = slide_width_in - 2 * margins_in
    text_col_w_in = max(0.1, total_width_in * left_col_ratio)
    img_col_w_in = max(0.1, total_width_in - text_col_w_in - gap_in)

    # Текст слева
    text_box = slide.shapes.add_textbox(
        left=Inches(margins_in),
        top=content_top,
        width=Inches(text_col_w_in),
        height=content_height,
    )
    tf = text_box.text_frame
    tf.clear()
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text or ""
    p.font.size = Pt(text_font_size_pt)
    p.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
    p.line_spacing = 1.2

    # Картинка справа (вписываем с сохранением пропорций)
    img_bytes = _pil_to_bytes(pil_img.convert("RGBA"))
    img_w, img_h = pil_img.size
    img_aspect = (img_w / img_h) if img_h else 1.0

    img_target_w_in = img_col_w_in
    img_target_h_in = float(content_height) / float(Inches(1))

    if img_aspect >= (img_target_w_in / img_target_h_in):
        final_w_in = img_target_w_in
        final_h_in = final_w_in / img_aspect
    else:
        final_h_in = img_target_h_in
        final_w_in = final_h_in * img_aspect

    img_left = Inches(margins_in + text_col_w_in + gap_in)
    img_top = content_top + padding_top + (content_height - Inches(final_h_in)) / 2

    slide.shapes.add_picture(
        io.BytesIO(img_bytes),
        left=img_left,
        top=img_top,
        width=Inches(final_w_in),
        height=Inches(final_h_in),
    )


def build_pptx_from_slides(
        slides: List,
        images: List[Image.Image],
        output_path: str = "presentation_slides.pptx",
        slide_width_in: float = 13.33,
        slide_height_in: float = 7.5,
        **layout_kwargs
) -> str:
    """
    Создаёт PPTX из списка слайдов и списка PIL-изображений.
    slides: список словарей с ключами 'title' и 'text'
    images: список PIL.Image (длина должна соответствовать slides)
    output_path: путь для сохранения
    layout_kwargs: параметры верстки, проксируются в _add_slide_with_layout
                   (left_col_ratio, gap_in, margins_in, title_height_in, title_font_size_pt, text_font_size_pt)
    """
    if not slides:
        raise ValueError("Список slides пуст.")
    if not images:
        raise ValueError("Список images пуст.")
    if len(images) != len(slides):
        raise ValueError(f"Длины не совпадают: slides={len(slides)} vs images={len(images)}")

    prs = PPTX()
    prs.slide_width = Inches(slide_width_in)
    prs.slide_height = Inches(slide_height_in)

    for i, (sl, img) in enumerate(zip(slides, images), 1):
        title = sl.title
        text = sl.slide_text
        _add_slide_with_layout(
            prs,
            title=title,
            text=text,
            pil_img=img,
            slide_width_in=slide_width_in,
            slide_height_in=slide_height_in,
            **layout_kwargs
        )

    prs.save(output_path)
    return os.path.abspath(output_path)
