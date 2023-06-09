import csv
import pickle

import aiohttp
from fuzzywuzzy import fuzz


def save_obj_as_pickle(obj, file_path):
    with open(file_path, "wb") as pickle_file:
        pickle.dump(obj, pickle_file)


def load_obj_from_pickle(file_path):
    with open(file_path, "rb") as pickle_file:
        obj = pickle.load(pickle_file)
    return obj


def find_closest_match(string, string_list):
    best_match = None
    best_score = 0

    for candidate in string_list:
        score = fuzz.ratio(string, candidate)
        if score > best_score:
            best_score = score
            best_match = candidate

    return best_match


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
