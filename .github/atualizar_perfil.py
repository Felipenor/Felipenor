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


def draw_snake():
    html = fetch(f"https://github.com/users/{USER}/contributions")
    entries = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="contribution-day-component-(\d+)-(\d+)"[^>]*data-level="([0-4])"',
        html,
    )
    if len(entries) < 350:
        raise ValueError("Gráfico de contribuições incompleto")

    activity = {(int(column), int(row)): int(level) for _, row, column, level in entries}
    remaining = {cell for cell, level in activity.items() if level}
    route = [(0, 0)]
    while remaining:
        x, y = route[-1]
        target_x, target_y = min(remaining, key=lambda cell: (abs(cell[0] - x) + abs(cell[1] - y), cell))
        for target in ((target_x, y), (target_x, target_y)):
            while route[-1] != target:
                x, y = route[-1]
                x += (target[0] > x) - (target[0] < x)
                y += (target[1] > y) - (target[1] < y)
                route.append((x, y))
                remaining.discard((x, y))
        remaining.discard((target_x, target_y))

    def center(cell):
        x, y = cell
        return 35 + 15 * x, 107 + 15 * y

    visited = {}
    commands = []
    for index, cell in enumerate(route):
        visited.setdefault(cell, index)
        x, y = center(cell)
        commands.append(f"{'L' if index else 'M'}{x},{y}")

    path = " ".join(commands)
    steps = len(route) - 1
    duration = max(12, min(36, steps * 0.17))
    cells = []
    for cell, level in sorted(activity.items()):
        x, y = center(cell)
        shape = f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2"'
        cells.append(f'{shape} fill="{COLORS[0]}"/>')
        if level:
            progress = visited[cell] / steps if steps else 0
            freeze = min(0.99999, max(0.00001, 0.04 + progress * 0.9))
            cells.append(
                f'{shape} class="food" fill="{COLORS[level]}">'
                f'<animate class="motion" attributeName="opacity" dur="{duration}s" repeatCount="indefinite" '
                f'calcMode="discrete" values="1;0;0" keyTimes="0;{freeze:.5f};1"/></rect>'
            )

    snake = []
    if steps:
        for segment in range(5, -1, -1):
            delay = duration * 0.9 * segment / steps
            radius = 6 if segment == 0 else 5
            color = "#FDE68A" if segment == 0 else "#C4B5FD"
            snake.append(
                f'<circle r="{radius}" fill="{color}">'
                f'<animateMotion class="motion" begin="{delay:.4f}s" dur="{duration}s" repeatCount="indefinite" '
                f'path="{path}" origin="default" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;0.04;0.94;1"/>'
                '</circle>'
            )

    dates = sorted(entry[0] for entry in entries)
    period = " a ".join(date.fromisoformat(day).strftime("%d/%m/%Y") for day in (dates[0], dates[-1]))
    grid = "\n".join(cells)
    body = "\n".join(snake)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="246" viewBox="0 0 860 246" role="img" aria-labelledby="title description">
<title id="title">Cobrinha das contribuições de Felipenor</title>
<desc id="description">Uma cobrinha percorre a grade e come os quadrados coloridos dos dias com atividade pública.</desc>
<style>
text {{ font-family: Consolas, "Liberation Mono", monospace; }}
@media (prefers-reduced-motion: reduce) {{
  .snake {{ display: none; }}
  .food {{ opacity: 1 !important; }}
}}
</style>
<rect x="1" y="1" width="858" height="244" rx="18" fill="#0D1626" stroke="#36506B" stroke-width="2"/>
<text x="29" y="43" font-size="24" font-weight="bold" fill="#F8FAFC">Cobrinha das contribuições</text>
<text x="29" y="71" font-size="15" fill="#A5D8FF">Felipenor · {period}</text>
{grid}
<g class="snake">
{body}
</g>
<text x="29" y="225" font-size="13" fill="#B4C5DA">Atividade pública no GitHub</text>
</svg>
"""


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
    svg = draw_snake()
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
    readme = readme.replace("## 🟩 Blocos de contribuições", "## 🐍 Cobrinha das contribuições")
    readme = readme.replace("Blocos animados caindo sobre os dias com contribuições públicas de Felipenor", "Cobrinha animada comendo os quadrados das contribuições públicas de Felipenor")
    SVG.write_text(svg, encoding="utf-8")
    README.write_text(readme, encoding="utf-8")


if __name__ == "__main__":
    main()
