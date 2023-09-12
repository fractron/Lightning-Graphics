import asyncio
import os

import aiofiles

from utils.utils import (
    get_safe_filename,
    load_obj_from_pickle,
)

from utils.text import find_closest_match
from PIL import Image
import openai

IMAGES_FOLDER = "images"


def get_image_from_openai(prompt):
    response = openai.Image.create(
        prompt=prompt,
        n=1,
        size="1024x1024",
    )
    return response["data"][0]["url"]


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


def resize_image(file_path, basewidth=1080):
    img = Image.open(file_path)
    wpercent = basewidth / float(img.size[0])
    hsize = int((float(img.size[1]) * float(wpercent)))
    img = img.resize((basewidth, hsize), Image.LANCZOS)
    if not img.size == (1080, 1080):
        return
    img.save(file_path)
    return file_path
