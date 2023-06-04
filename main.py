import asyncio
import os
import platform

import aiofiles
import aiohttp
from keybert import KeyBERT

from photoshop import Session
from PIL import Image

kw_model = KeyBERT()

IMAGES_FOLDER = "images"
DESIGNS_FOLDER = "designs"
TEMPLATES_FOLDER = "templates"


def get_keywords(text):
    keywords = kw_model.extract_keywords(text)
    return keywords[0][0]


async def create_session(headers={}, timeout=50, **kwargs):
    session_timeout = aiohttp.ClientTimeout(
        total=timeout * 1.5,
        sock_connect=timeout,
        sock_read=timeout,
    )
    return aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(ssl=False),
        timeout=session_timeout,
        headers=headers,
        **kwargs,
    )


# NEWS or any desired Content API Integration
async def get_news(http):
    news_api_url = os.environ.get("NEWS_API_URL")
    news_api_key = os.environ.get("NEWS_API_KEY")
    r = await http.get(
        news_api_url, params={"apikey": news_api_key, "language": "en"}
    )
    return await r.json()


async def get_image(prompt, http):
    url = os.environ.get("STABLE_DIFFUSION_URL")
    key = os.environ.get("STABLE_DIFFUSION_KEY")
    body = {"key": key, "prompt": prompt, "width": 1024, "height": 1024}
    r = await http.post(url, data=body)
    resp = await r.json()
    while True:
        if resp["status"] == "processing":
            print(f"Processing.. Retrying after {resp['eta']} seconds")
            await asyncio.sleep(resp["eta"])
            r = await http.post(resp["fetch_result"])
            resp = await r.json()
        else:
            break

    return resp


async def download_image(image_data, http):
    url = image_data["output"][0]
    file_name = image_data["meta"]["prompt"]
    r = await http.get(url)

    file_path = f"{IMAGES_FOLDER}/{file_name}.png"
    f = await aiofiles.open(file_path, mode="wb+")
    await f.write(await r.read())
    await f.close()
    resize_image(file_path)
    return file_path


def resize_image(file_path, basewidth=1080):
    img = Image.open(file_path)
    wpercent = basewidth / float(img.size[0])
    hsize = int((float(img.size[1]) * float(wpercent)))
    img = img.resize((basewidth, hsize), Image.LANCZOS)
    img.save(file_path)


def create_design(template_path, text, image_path):
    with Session(os.path.abspath(template_path), action="open") as ps:
        doc = ps.active_document

        texts = doc.layerSets.getByName("Texts")
        content_layer = texts.artLayers.getByName("lightninggraphics.io")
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
        psd_file = os.path.abspath(f"{DESIGNS_FOLDER}/{text[:10]}.psd")
        doc.saveAs(psd_file, options, True)


async def main():
    async with await create_session() as http:
        news = await get_news(http)
        story = news["results"][0]
        keyword = get_keywords(story["content"])
        print(keyword)
        image_data = await get_image(keyword, http)
        print(image_data)
        if image_data["status"] != "failed":
            image_path = await download_image(image_data, http)
        create_design(
            f"{TEMPLATES_FOLDER}/Design_Template_Fractron.psd",
            story["description"],
            image_path,
        )


if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
