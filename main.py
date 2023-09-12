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
    get_max_character_width,
    get_safe_filename,
    insert_carriage_returns,
    load_obj_from_pickle,
    remove_text_after_last_period,
    resize_image,
    translate_to_spanish,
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
    headers = {
        "X-RapidAPI-Key": os.getenv("RAPIDAPI_KEY"),
        "X-RapidAPI-Host": "crypto-news16.p.rapidapi.com",
    }

    r = await http.get(os.getenv("CRYPTO_API_URL"), headers=headers)

    data = await r.json()
    return [news["title"] for news in data]


async def get_image(keywords, http):
    prompt = ", ".join(keywords)
    if image := await get_image_from_segmind(prompt, http):
        return image
    # image_url = get_image_from_midjourney(keywords)
    # if image := await download_image(
    #     image_url, get_safe_filename(prompt), http
    # ):
    #     return image

    raise Exception("Image generation failed")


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
        print(f"Downloading image...{url}")
        r = await http.get(url)
        file_path = f"{IMAGES_FOLDER}/{file_name}.png"
        return await _download_image(r, file_path)
    except Exception as e:
        print("Download image failed", e)
        return


async def _download_image(r, file_path):
    f = await aiofiles.open(file_path, mode="wb+")
    await f.write(await r.read())
    await f.close()
    if file_path := resize_image(file_path):
        return file_path


async def get_image_from_segmind(prompt, http):
    data = {
        "prompt": prompt,
        "style": "base",
        "samples": 1,
        "scheduler": "dpmpp_sde_ancestral",
        "num_inference_steps": 25,
        "guidance_scale": 8,
        "strength": 1,
        "seed": 468685,
        "img_width": 1024,
        "img_height": 1024,
        "refiner": "yes",
        "base64": False,
    }
    url = f"{os.getenv('SEGMIND_API_URL')}/v1/sdxl1.0-txt2img"
    r = await http.post(
        url,
        json=data,
        headers={"x-api-key": os.getenv("SEGMIND_API_KEY")},
    )
    file_path = f"{IMAGES_FOLDER}/{get_safe_filename(prompt)}.png"
    if r.status == 200:
        return await _download_image(r, file_path)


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
        content_layer = texts.artLayers.getByName("Chikocorp.com")

        font_size = 30
        content_layer.textItem.size = font_size
        font_file = "fonts/OpenSans-Bold.ttf"
        avg_char_width = get_max_character_width(font_file, font_size)

        num_chars = int(
            1080 / (avg_char_width * 1.4)
        )  # 1.4 to account for spacing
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
        save_to_psd(doc, ps, get_safe_filename(text))
        save_to_png(doc, ps, get_safe_filename(text))
        doc.close(2)
        ps.app.Quit()


def save_to_psd(doc, ps, filename):
    options = ps.PhotoshopSaveOptions()
    psd_file = os.path.abspath(f"{DESIGNS_FOLDER}/{filename}.psd")
    doc.saveAs(psd_file, options, True)

# save to jpg

# def save_to_jpeg(doc, ps, filename):
#     options = ps.JPEGSaveOptions()
#     psd_file = os.path.abspath(f"{DESIGNS_FOLDER}/{filename}.jpeg")
#     doc.saveAs(psd_file, options, True)

def save_to_png(doc, ps, filename):
    options = ps.PhotoshopSaveOptions()
    psd_file = os.path.abspath(f"{DESIGNS_FOLDER}/{filename}.png")
    doc.saveAs(psd_file, options, True)

async def main():
    async with await create_session() as http:
        news = await get_news(http)
        for story in news:
            try:
                print(story)
                keywords = get_keywords(story, n=3)
                image_path = await get_image(keywords, http)
                print(image_path)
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
