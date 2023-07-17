import asyncio
import os
import platform

import aiofiles
import openai
from keybert import KeyBERT

from photoshop import Session
from utils import (
    create_session,
    find_closest_match,
    get_average_character_width,
    get_safe_filename,
    insert_carriage_returns,
    load_obj_from_pickle,
    remove_text_after_last_period,
    resize_image,
)

kw_model = KeyBERT()

IMAGES_FOLDER = "images"
DESIGNS_FOLDER = "designs"
TEMPLATES_FOLDER = "templates"


def get_keywords(text, n=3):
    keywords = kw_model.extract_keywords(text, top_n=n)
    kwords = [k[0] for k in keywords]
    return kwords


# NEWS or any desired Content API Integration
async def get_news(http):
    news_api_url = os.getenv("NEWS_API_URL")
    news_api_key = os.getenv("NEWS_API_KEY")
    r = await http.get(
        news_api_url, params={"apikey": news_api_key, "language": "en"}
    )
    return await r.json()


async def get_image(keywords, http):
    prompt = ", ".join(keywords)
    if image_url := get_image_from_midjourney(keywords):
        if image := await download_image(
            image_url, get_safe_filename(prompt), http
        ):
            return image
    keys = os.getenv("STABLE_DIFFUSION_KEYS")
    keys = keys.split(":")
    for key in keys:
        resp = await get_image_from_stable_diffusion(key, prompt, http)
        if resp:
            image_url = resp["output"][0]
            if image := await download_image(
                image_url, get_safe_filename(prompt), http
            ):
                return image

    raise Exception("All the keys expired!")


def get_image_from_midjourney(keywords):
    data_path = "lookup/midjourney.pkl"
    data = load_obj_from_pickle(data_path)

    if match := find_closest_match(keywords, list(data.keys())):
        return data[match]


async def get_image_from_stable_diffusion(key, prompt, http):
    url = os.getenv("STABLE_DIFFUSION_URL")
    body = {"key": key, "prompt": prompt, "width": 1024, "height": 1024}
    r = await http.post(url, data=body)
    resp = await r.json()

    while True:
        print(resp)
        if resp["status"] in {"error", "failed"}:
            return
        if resp["status"] == "processing":
            print(f"Processing image.. Retrying after {resp['eta']} seconds")
            await asyncio.sleep(resp["eta"])
            r = await http.post(resp["fetch_result"])
            resp = await r.json()
        else:
            break

    return resp


async def download_image(url, file_name, http):
    try:
        r = await http.get(url)
        file_path = f"{IMAGES_FOLDER}/{file_name}.png"
        f = await aiofiles.open(file_path, mode="wb+")
        await f.write(await r.read())
        await f.close()
        if file_path := resize_image(file_path):
            return file_path
    except Exception as e:
        print("Download image failed", e)
        return


async def get_text_summary(text):
    openai.api_key = os.getenv("OPENAI_API_KEY")

    response = await openai.Completion.acreate(
        model="text-davinci-003",
        prompt=f"{text}\n\nTl;dr in about 160 words",
        temperature=1,
        max_tokens=200,
        top_p=1.0,
        frequency_penalty=0.0,
        presence_penalty=1,
    )
    return remove_text_after_last_period(
        response["choices"][0]["text"].lstrip(": ")
    )


def create_design(template_path, text, image_path):
    with Session(os.path.abspath(template_path), action="open") as ps:
        doc = ps.active_document

        texts = doc.layerSets.getByName("Texts")
        content_layer = texts.artLayers.getByName("lightninggraphics.io")

        font_size = 16
        content_layer.textItem.size = font_size
        font_file = "fonts/poppins-regular.ttf"
        avg_char_width = get_average_character_width(font_file, font_size)

        num_chars = int(1080 / avg_char_width)
        text = insert_carriage_returns(text, num_chars)
        content_layer.textItem.contents = text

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

        options = ps.PhotoshopSaveOptions()
        psd_file = os.path.abspath(
            f"{DESIGNS_FOLDER}/{get_safe_filename(text)}.psd"
        )
        doc.saveAs(psd_file, options, True)
        doc.close(2)
        ps.app.Quit()


async def main():
    async with await create_session() as http:
        news = await get_news(http)
        for story in news["results"]:
            try:
                keywords = get_keywords(story["content"])
                print(keywords)
                image_path = await get_image(keywords, http)
                print(image_path)
                summary = await get_text_summary(story["content"])
                print(summary)
                create_design(
                    f"{TEMPLATES_FOLDER}/Design_Template_Fractron.psd",
                    summary,
                    image_path,
                )
            except Exception as e:
                print(e)
                continue


if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
