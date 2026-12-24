import hashlib
import json
import os
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

USER = "Felipenor"
API = "https://api.github.com"
SVG = Path("assets/contribution-blocks.svg")
README = Path("README.md")
COLORS = ("#172638", "#125849", "#17886b", "#2bb994", "#74f2bc")


def fetch(url):
    headers = {"User-Agent": "Felipenor-profile"}
    if url.startswith(API + "/") and os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return response.read().decode("utf-8")


def draw_blocks():
    html = fetch(f"https://github.com/users/{USER}/contributions")
    entries = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="contribution-day-component-(\d+)-(\d+)"[^>]*data-level="([0-4])"',
        html,
    )
    if len(entries) < 350:
        raise ValueError("Gráfico de contribuições incompleto")
    cells = []
    blocks = []
    for _, row, column, level in sorted(entries, key=lambda entry: entry[0]):
        x = 29 + 15 * int(column)
        y = 168 + 15 * int(row)
        shape = f'x="{x}" y="{y}" width="12" height="12" rx="2"'
        cells.append(f"<rect {shape}/>")
        if int(level):
            delay = (len(blocks) * 73) % 4300 / 1000
            blocks.append(
                f'<rect class="drop" style="--delay:{delay}s;--travel:{y - 52}px" '
                f'{shape} fill="{COLORS[int(level)]}"/>'
            )
    dates = sorted(entry[0] for entry in entries)
    period = " a ".join(date.fromisoformat(day).strftime("%d/%m/%Y") for day in (dates[0], dates[-1]))
    svg = SVG.read_text(encoding="utf-8")
    svg, period_count = re.subn(r"Felipenor · [^<]+", f"Felipenor · {period}", svg)
    draw = f'<g clip-path="url(#board)">\n<g fill="{COLORS[0]}">\n'
    draw += "\n".join(cells) + "\n</g>\n" + "\n".join(blocks) + "\n</g>"
    svg, draw_count = re.subn(r'<g clip-path="url\(#board\)">[\s\S]*?(?=\n<text x="29" y="288")', draw, svg)
    if period_count != 1 or draw_count != 1:
        raise ValueError("Estrutura inesperada no SVG de contribuições")
    return svg


def language_table():
    totals = Counter()
    projects = Counter()
    page = 1
    while True:
        repos = json.loads(fetch(f"{API}/users/{USER}/repos?type=owner&per_page=100&page={page}"))
        for repo in repos:
            if repo["fork"] or repo["private"]:
                continue
            sizes = json.loads(fetch(repo["languages_url"]))
            totals.update(sizes)
            projects.update(sizes.keys())
        if len(repos) < 100:
            break
        page += 1
    total_bytes = sum(totals.values())
    lines = [
        "## 📊 Linguagens nos meus projetos",
        "",
        "Participação por volume de código nos meus repositórios públicos próprios. Atualização diária pelo GitHub Actions.",
        "",
        "| Linguagem | % do código | Repositórios |",
        "| --- | ---: | ---: |",
    ]
    for language, size in totals.most_common():
        percent = f"{100 * size / total_bytes:.2f}".replace(".", ",")
        lines.append(f"| {language} | {percent}% | {projects[language]} |")
    return "\n".join(lines)


def main():
    svg = draw_blocks()
    marker = hashlib.sha256(svg.encode("utf-8")).hexdigest()[:12]
    readme = README.read_text(encoding="utf-8")
    image = f"https://raw.githubusercontent.com/{USER}/{USER}/main/{SVG.as_posix()}?v={marker}"
    readme, count = re.subn(r'https://raw\.githubusercontent\.com/[^"\s]+/assets/contribution-blocks\.svg(?:\?[^"\s]+)?', image, readme)
    if count != 1:
        raise ValueError("Link do gráfico não encontrado no README")
    table = f"<!-- linguagens:inicio -->\n{language_table()}\n<!-- linguagens:fim -->"
    if "<!-- linguagens:inicio -->" in readme:
        readme = re.sub(r"<!-- linguagens:inicio -->[\s\S]*?<!-- linguagens:fim -->", lambda _: table, readme)
    else:
        heading = "## 🟩 Blocos de contribuições"
        if heading not in readme:
            raise ValueError("Seção de contribuições não encontrada")
        readme = readme.replace(heading, f"{table}\n\n{heading}", 1)
    SVG.write_text(svg, encoding="utf-8")
    README.write_text(readme, encoding="utf-8")


if __name__ == "__main__":
    main()
