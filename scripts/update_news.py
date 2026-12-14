import urllib.request
import xml.etree.ElementTree as ET
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from datetime import datetime, timezone, timedelta
import re

FEEDS = {
    "राष्ट्रीय समाचार": [
        "https://www.thehindu.com/news/national/feeder/default.rss",
        "https://indianexpress.com/section/india/feed/",
    ],
    "अंतरराष्ट्रीय और भू-राजनीति": [
        "https://www.thehindu.com/news/international/feeder/default.rss",
        "https://indianexpress.com/section/world/feed/",
    ],
    "अर्थव्यवस्था और व्यापार": [
        "https://www.thehindu.com/business/feeder/default.rss",
        "https://indianexpress.com/section/business/feed/",
    ],
    "विज्ञान, तकनीक और AI": [
        "https://www.thehindu.com/sci-tech/feeder/default.rss",
        "https://indianexpress.com/section/technology/feed/",
    ],
    "संपादकीय और विचार": [
        "https://www.thehindu.com/opinion/feeder/default.rss",
        "https://indianexpress.com/section/opinion/editorials/feed/",
    ],
}

BLOCKED = re.compile(
    r"chhattisgarh|raigarh|gharghoda|bhengari",
    re.I
)

class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)

def clean(value):
    parser = TextOnly()
    parser.feed(value or "")
    return re.sub(r"\s+", " ", parser.get_text()).strip()

def tag_text(element, names):
    for name in names:
        found = element.find(name)
        if found is not None and found.text:
            return found.text.strip()
    return ""

def get_items(url, category):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "KhabarBoxNewsBot/1.0"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        data = response.read()

    root = ET.fromstring(data)
    items = root.findall(".//item")
    if not items:
        items = root.findall(".//{*}entry")

    results = []
    for item in items:
        title = tag_text(item, ["title", "{*}title"])
        link = tag_text(item, ["link", "{*}link"])

        if not link:
            link_element = item.find("{*}link")
            if link_element is not None:
                link = link_element.attrib.get("href", "")

        description = tag_text(
            item,
            ["description", "{*}description",
             "{*}encoded", "{*}summary", "{*}content"]
        )

        title = clean(title)
        description = clean(description)

        if not title or not link.startswith("https://"):
            continue
        if BLOCKED.search(title + " " + description):
            continue

        results.append({
            "title": title,
            "description": description[:450],
            "link": link,
            "category": category,
        })

    return results

def main():
    all_items = []
    for category, urls in FEEDS.items():
        for url in urls:
            try:
                items = get_items(url, category)
                all_items.extend(items[:10])
                print(f"OK: {category} — {len(items)} खबरें")
            except Exception as error:
                print(f"WARNING: {url} — {error}")

    unique = {}
    for item in all_items:
        unique.setdefault(item["link"], item)

    if not unique:
        raise SystemExit("ERROR: कोई RSS खबर नहीं मिली। पुरानी वेबसाइट सुरक्षित है।")

    sections = []
    for category in FEEDS:
        items = [x for x in unique.values() if x["category"] == category]
        if not items:
            continue

        cards = []
        for item in items[:8]:
            cards.append(
                '<article style="padding:14px 0;border-bottom:1px solid #ddd">'
                f'<h3><a href="{escape(item["link"], quote=True)}" '
                'target="_blank" rel="noopener noreferrer">'
                f'{escape(item["title"])}</a></h3>'
                f'<p>{escape(item["description"])}</p>'
                '<small>मूल स्रोत पर पूरी खबर पढ़ें ↗</small>'
                '</article>'
            )

        sections.append(
            f'<div><h3>{escape(category)}</h3>'
            + "".join(cards) + '</div>'
        )

    now = datetime.now(timezone.utc).astimezone(
        timezone(timedelta(hours=5, minutes=30))
    )
    content = (
        f'<p><strong>अंतिम अपडेट:</strong> {now:%d-%m-%Y, %I:%M %p} IST</p>'
        + "".join(sections)
        + '<p><small>खबरों के शीर्षक और विवरण मूल प्रकाशकों के RSS से लिए गए हैं। '
          'मूल रिपोर्ट पढ़ने के लिए स्रोत लिंक खोलें।</small></p>'
    )

    path = Path("index.html")
    page = path.read_text(encoding="utf-8")
    start = "<!-- AUTO_NEWS_START -->"
    end = "<!-- AUTO_NEWS_END -->"

    if start not in page or end not in page:
        raise SystemExit("ERROR: News section markers नहीं मिले।")

    replacement = start + (
        '\n<section id="automatic-news" '
        'style="padding:24px;margin:24px auto;max-width:1100px">'
        '<h2>आज की ताज़ा खबरें</h2>'
        + content +
        '</section>\n'
    ) + end

    page = re.sub(
        re.escape(start) + r".*?" + re.escape(end),
        lambda _: replacement,
        page,
        count=1,
        flags=re.S
    )
    path.write_text(page, encoding="utf-8")
    print(f"SUCCESS: {len(unique)} खबरें वेबसाइट में प्रकाशित हुईं।")

if __name__ == "__main__":
    main()
