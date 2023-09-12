import csv
import pickle

import os
import aiohttp


def save_obj_as_pickle(obj, file_path):
    with open(file_path, "wb") as pickle_file:
        pickle.dump(obj, pickle_file)


def load_obj_from_pickle(file_path):
    with open(file_path, "rb") as pickle_file:
        obj = pickle.load(pickle_file)
    return obj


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


def write_dict_to_csv(data, csv_file_path):
    with open(csv_file_path, "w+", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)


def get_safe_filename(text):
    return "".join(
        [c for c in text[:10] if c.isalpha() or c.isdigit() or c == " "]
    ).rstrip()


def save_to_psd(doc, ps, file_path):
    options = ps.PhotoshopSaveOptions()
    psd_file = os.path.abspath(file_path)
    doc.saveAs(psd_file, options, True)


def save_to_jpeg(doc, ps, file_path):
    options = ps.JPEGSaveOptions()
    psd_file = os.path.abspath(file_path)
    doc.saveAs(psd_file, options, True)


def save_to_png(doc, ps, file_path):
    options = ps.PNGSaveOptions()
    psd_file = os.path.abspath(file_path)
    doc.saveAs(psd_file, options, True)
