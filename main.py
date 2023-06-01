import asyncio
import os
import platform

import aiofiles
import aiohttp
import photoshop.api as ps
from keybert import KeyBERT

from photoshop import Session

kw_model = KeyBERT()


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
    body = {"key": key, "prompt": prompt}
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


IMAGES_FOLDER = "images"


async def download_image(image_data, http):
    url = image_data["output"][0]
    file_name = image_data["meta"]["prompt"]
    r = await http.get(url)

    file_path = f"{IMAGES_FOLDER}/{file_name}.png"
    f = await aiofiles.open(file_path, mode="wb+")
    await f.write(await r.read())
    await f.close()
    return file_path


DESIGNS_FOLDER = "designs"


def create_design(text, image_path):
    # Need to improve design, just putting text on image
    
    with Session() as ps:
        doc = ps.app.documents.add(name="main", width=512, height=512)
        desc = ps.ActionDescriptor
        desc.putPath(
            ps.app.charIDToTypeID("null"), os.path.abspath(image_path)
        )
        event_id = ps.app.charIDToTypeID("Plc ")
        ps.app.executeAction(event_id, desc)
        text_color = ps.SolidColor()
        text_color.rgb.red = 255
        new_text_layer = doc.artLayers.add()
        new_text_layer.kind = ps.LayerKind.TextLayer
        new_text_layer.textItem.contents = text
        new_text_layer.textItem.position = [80, 400]
        new_text_layer.textItem.size = 15
        new_text_layer.textItem.color = text_color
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
        create_design(story["title"], image_path)


if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
