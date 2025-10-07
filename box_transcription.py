from pathlib import Path
import json
import sys
import os
import csv
import re

from google import genai
from google.genai import types
from pydantic import BaseModel


class Box(BaseModel):
    node_title: str
    description: str
    earliest: str
    latest: str


def load_images(directory):
    """from a directory of jepgs, return a list of Parts for the LLM"""
    ims = []
    for i in Path(directory).rglob('*.jpg'):
        with i.open('rb') as f:
            ims.append(types.Part.from_bytes(
            data=f.read(),
            mime_type='image/jpeg'
        ))
    return ims


def transcribe_units(directory):
    """load a directory of images as Parts, send to LLM and return data in JSON structure"""
    client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=list[Box]
    )
    prompt = """
    Transcribe the text for each box in the images provided.
    Output a JSON list with an entry for each box.
    Transcribe any printed text on the white label in key 'node_title', removing any new line characters.
    Transcribe any handwritten text on the front of the box in key 'description'. 
    If there are dates in the handwritten text, record the earliest date in key 'earliest' and the earliest date in
    key 'latest', formatting both dates as ISO 8601 strings.
    """
    contents = [prompt] + load_images(directory)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=contents,
        config=config
    )
    try:
        return json.loads(response.text)
    except exception as e:
        print(e)
        return response.text


def parse_unit_list(csv_file):
    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        return rows


def reconcile_output(gemini_data, csv_file):
    units = parse_unit_list(csv_file)
    for entry in gemini_data:
        n = re.search(r'([A-Z0-9.\-]+) Unit (\d{,4})', entry['node_title'], flags=re.IGNORECASE)
        if n is not None:
            unit = [x for x in units if x['Node Title']]


def main(input_dir):
    csv_file = Path(input_dir, 'unit_list.csv')
    with csv_file.open('w', encoding='utf-8', newline='') as f:
        fieldnames = ['node_title', 'description', 'earliest', 'latest']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in transcribe_units(input_dir):
            writer.writerow(row)


if __name__ == '__main__':
    main(sys.argv[1])