import asyncio
import os
import platform

from photoshop import Session
from utils.images import get_image_from_segmind
from utils.text import (
    get_keywords,
    get_max_character_width,
    insert_carriage_returns,
    translate_to_spanish,
)
from utils.utils import (
    create_session,
    get_safe_filename,
    save_to_png,
    save_to_psd,
)

DESIGNS_FOLDER = "designs"
TEMPLATES_FOLDER = "templates"


# NEWS or any desired Content API Integration
async def get_news(http):
    headers = {
        "X-RapidAPI-Key": os.getenv("RAPIDAPI_KEY"),
        "X-RapidAPI-Host": "crypto-news16.p.rapidapi.com",
    }

    r = await http.get(os.getenv("CRYPTO_API_URL"), headers=headers)

    data = await r.json()
    return [news["title"] for news in data]


async def get_image(prompt, http):
    if image_path := await get_image_from_segmind(prompt, http):
        return image_path
    # image_url = get_image_from_midjourney(keywords)
    # if image := await download_image(
    #     image_url, get_safe_filename(prompt), http
    # ):
    #     return image

    print("Image generation failed")
    return


def create_design(template_path, text, image_path):
    with Session(os.path.abspath(template_path), action="open") as ps:
        doc = ps.active_document

        texts = doc.layerSets.getByName("Texts")
        content_layer = texts.artLayers.getByName("Chikocorp.com")

        font_size = 30
        content_layer.textItem.size = font_size
        font_file = "fonts/OpenSans-Bold.ttf"
        max_char_width = get_max_character_width(font_file, font_size)

        num_chars = int(
            1080 / (max_char_width * 1.6)
        )  # 1.6 to account for spacing
        formatted_text = insert_carriage_returns(text, num_chars).upper()
        content_layer.textItem.contents = formatted_text
        content_layer.textItem.font = "OpenSans-Bold"

        background = doc.layerSets.getByName("Background")
        bg_image = background.artLayers.getByName("Bg Place")

        doc.activeLayer = bg_image
        desc = ps.ActionDescriptor
        desc.putPath(
            ps.app.charIDToTypeID("null"), os.path.abspath(image_path)
        )
        event_id = ps.app.charIDToTypeID(
            "Plc "
        )  # `Plc` needs one space in here.
        ps.app.executeAction(event_id, desc)
        file_path = f"{DESIGNS_FOLDER}/{get_safe_filename(text)}.jpeg"
        save_to_psd(doc, ps, file_path)
        save_to_png(doc, ps, file_path)
        doc.close(2)
        ps.app.Quit()


async def main():
    async with await create_session() as http:
        news = await get_news(http)
        for story in news:
            try:
                print(story)
                while True:
                    prompt = input("Enter the prompt for the story: ")
                    image_path = await get_image(prompt, http)
                    if not image_path:
                        continue
                    print(f"Image generated at {image_path}")
                    accept = input("Accept the image? Y or N: ")
                    if accept.upper() == "Y":
                        break
                create_design(
                    f"{TEMPLATES_FOLDER}/Chiko_Crypto_Design_Template.psd",
                    await translate_to_spanish(story),
                    image_path,
                )
            except Exception as e:
                print(e)
                continue


if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
