import html
import json
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from recommender import get_recommendations, get_allowed_ratings

PORT = 8000
POSTER_CACHE = {}

ALL_GENRES = [
    "Action & Adventure", "Anime Features", "Anime Series", "British TV Shows",
    "Children & Family Movies", "Classic & Cult TV", "Classic Movies", "Comedies",
    "Crime TV Shows", "Cult Movies", "Documentaries", "Docuseries", "Dramas",
    "Faith & Spirituality", "Horror Movies", "Independent Movies", "International Movies",
    "International TV Shows", "Kids' TV", "Korean TV Shows", "LGBTQ Movies", "Movies",
    "Music & Musicals", "Reality TV", "Romantic Movies", "Romantic TV Shows",
    "Sci-Fi & Fantasy", "Science & Nature TV", "Spanish-Language TV Shows",
    "Sports Movies", "Stand-Up Comedy", "Stand-Up Comedy & Talk Shows",
    "TV Action & Adventure", "TV Comedies", "TV Dramas", "TV Horror", "TV Mysteries",
    "TV Sci-Fi & Fantasy", "TV Shows", "TV Thrillers", "Teen TV Shows", "Thrillers"
]

POSTER_GRADIENTS = [
    "linear-gradient(135deg, #1a2a6c, #b21f1f, #fdbb2d)",
    "linear-gradient(135deg, #0f2027, #203a43, #2c5364)",
    "linear-gradient(135deg, #1e3c72, #2a5298)",
    "linear-gradient(135deg, #4b134f, #c94b4b)",
    "linear-gradient(135deg, #134e5e, #71b280)",
]


def get_poster_url(title: str, tipe: str) -> str:
    """Mengambil poster asli dari iTunes Search API (gratis tanpa API key)"""
    cache_key = f"{tipe}:{title}"
    if cache_key in POSTER_CACHE:
        return POSTER_CACHE[cache_key]

    try:
        entity = "movie" if tipe == "Movie" else "tvSeason"
        query = urllib.parse.quote(title)
        api_url = f"https://itunes.apple.com/search?term={query}&entity={entity}&limit=1"
        req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("results"):
                art = data["results"][0].get("artworkUrl100", "")
                if art:
                    high_res = art.replace("100x100bb", "400x400bb")
                    POSTER_CACHE[cache_key] = high_res
                    return high_res
    except Exception:
        pass

    POSTER_CACHE[cache_key] = ""
    return ""


def format_five_stars(similarity_score: float, max_score: float) -> tuple:
    """Mengubah skor cosine similarity menjadi skala bintang maksimal 5.0"""
    if max_score <= 0:
        rating_5 = 0.0
    else:
        ratio = similarity_score / max_score
        rating_5 = round(3.0 + (ratio * 2.0), 1)
        rating_5 = min(5.0, max(1.0, rating_5))

    full_stars = int(round(rating_5))
    empty_stars = 5 - full_stars
    stars_visual = ("&#9733;" * full_stars) + ("&#9734;" * empty_stars)
    return stars_visual, rating_5


def render_page(tipe="Movie", selected_genres=None, usia=17, top_n=5, results=None, searched=False):
    if selected_genres is None:
        selected_genres = ["Comedies"]

    genre_checkboxes = ""
    for g in ALL_GENRES:
        checked = "checked" if g in selected_genres else ""
        safe_g = html.escape(g)
        genre_checkboxes += f"""
        <label class="genre-item">
            <input type="checkbox" name="genres" value="{safe_g}" {checked}>
            <span>{safe_g}</span>
        </label>
        """

    results_html = ""
    if searched:
        allowed = sorted(list(get_allowed_ratings(usia)))
        results_html += f"""
        <div class="info-banner">
            <strong>Filter Aktif:</strong> Tipe <b>{html.escape(tipe)}</b> | Usia <b>{usia} tahun</b> 
            (Rating diizinkan: <code>{', '.join(allowed)}</code>) | Genre: <b>{html.escape(', '.join(selected_genres))}</b>
        </div>
        """

        if not results:
            results_html += """
            <div class="empty-state">
                <h3>Tidak ada tontonan yang cocok</h3>
                <p>Coba tambah pilihan genre lain atau sesuaikan tipe tontonan dengan usia penonton.</p>
            </div>
            """
        else:
            max_score = results[0]["similarity_score"] if results else 1.0
            results_html += '<div class="tix-results-wrapper">'
            results_html += f'<div class="tix-header-bar">Hasil Rekomendasi ({len(results)})</div>'

            for idx, item in enumerate(results, start=1):
                gradient = POSTER_GRADIENTS[(idx - 1) % len(POSTER_GRADIENTS)]
                stars_visual, rating_5 = format_five_stars(item["similarity_score"], max_score)
                poster_url = get_poster_url(item["title"], item["type"])

                if poster_url:
                    poster_html = f"""
                    <div class="tix-poster" style="background: url('{html.escape(poster_url)}') center/cover no-repeat;">
                        <span class="poster-badge">#{idx}</span>
                    </div>
                    """
                else:
                    poster_html = f"""
                    <div class="tix-poster" style="background: {gradient};">
                        <span class="poster-badge">#{idx}</span>
                        <div class="poster-title">{html.escape(item['title'].upper())}</div>
                    </div>
                    """

                results_html += f"""
                <div class="tix-card">
                    <div class="tix-breadcrumb">&lsaquo; Movie Details &bull; Rank #{idx}</div>

                    <div class="tix-card-top">
                        {poster_html}

                        <div class="tix-details">
                            <h3 class="tix-title">{html.escape(item['title'].upper())}</h3>

                            <div class="tix-rating-row">
                                <span class="tix-stars-icon">{stars_visual}</span>
                                <span class="tix-star-num">{rating_5} / 5.0</span>
                                <span class="tix-age-box">{html.escape(item['rating'])}</span>
                            </div>

                            <table class="tix-meta">
                                <tr>
                                    <td class="lbl">Genre</td>
                                    <td class="val">{html.escape(item['listed_in'])}</td>
                                </tr>
                                <tr>
                                    <td class="lbl">Tipe</td>
                                    <td class="val">{html.escape(item['type'])}</td>
                                </tr>
                                <tr>
                                    <td class="lbl">Usia</td>
                                    <td class="val">Aman ({usia} Tahun)</td>
                                </tr>
                            </table>

                            <div class="tix-pill-btn">Cosine Similarity: {item['similarity_percent']}%</div>
                        </div>
                    </div>

                    <div class="tix-tabs">
                        <div class="tix-tab active">SYNOPSIS</div>
                        <div class="tix-tab">SKOR KEMIRIPAN ({item['similarity_percent']}%)</div>
                    </div>
                    <div class="tix-synopsis">
                        {html.escape(item['description'])}
                    </div>
                </div>
                """
            results_html += '</div>'

    movie_selected = "selected" if tipe == "Movie" else ""
    tv_selected = "selected" if tipe == "TV Show" else ""

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sistem Rekomendasi Film & Series</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 20px; }}
        .container {{ max-width: 960px; margin: 0 auto; }}
        header {{ text-align: center; margin-bottom: 24px; padding: 20px; background: #1e293b; border-radius: 12px; border-bottom: 4px solid #e50914; }}
        header h1 {{ margin: 0 0 8px 0; color: #ffffff; }}
        header p {{ margin: 0; color: #94a3b8; }}
        .form-box {{ background: #1e293b; padding: 24px; border-radius: 12px; margin-bottom: 24px; }}
        .row {{ display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }}
        .col {{ flex: 1; min-width: 200px; }}
        label.title-lbl {{ display: block; font-weight: 600; margin-bottom: 6px; color: #f8fafc; }}
        select, input[type="number"] {{ width: 100%; padding: 10px; border-radius: 8px; border: 1px solid #334155; background: #0f172a; color: #fff; font-size: 15px; box-sizing: border-box; }}
        .genre-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 8px; max-height: 220px; overflow-y: auto; background: #0f172a; padding: 12px; border-radius: 8px; border: 1px solid #334155; }}
        .genre-item {{ display: flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; }}
        button {{ width: 100%; padding: 14px; background: #e50914; color: white; border: none; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer; margin-top: 12px; }}
        button:hover {{ background: #b80710; }}
        .info-banner {{ background: #1e293b; padding: 14px 18px; border-left: 4px solid #38bdf8; border-radius: 8px; margin-bottom: 18px; font-size: 14px; }}
        .empty-state {{ text-align: center; padding: 30px; background: #1e293b; border-radius: 10px; color: #94a3b8; }}

        .tix-results-wrapper {{
            background: #f4f6f9;
            padding: 20px;
            border-radius: 14px;
            color: #1a202c;
        }}
        .tix-header-bar {{
            text-align: center;
            font-size: 18px;
            font-weight: 800;
            color: #0b1a30;
            letter-spacing: 0.5px;
            padding-bottom: 14px;
            margin-bottom: 16px;
            border-bottom: 1px solid #e2e8f0;
        }}
        .tix-card {{
            background: #ffffff;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.06);
            margin-bottom: 18px;
            overflow: hidden;
            border: 1px solid #e2e8f0;
        }}
        .tix-breadcrumb {{
            padding: 12px 18px 0 18px;
            font-size: 13px;
            font-weight: 600;
            color: #4a5568;
        }}
        .tix-card-top {{
            display: flex;
            gap: 18px;
            padding: 14px 18px 18px 18px;
        }}
        .tix-poster {{
            width: 115px;
            min-width: 115px;
            height: 162px;
            border-radius: 8px;
            padding: 10px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            color: #ffffff;
            box-shadow: 0 4px 10px rgba(0,0,0,0.18);
            box-sizing: border-box;
        }}
        .poster-badge {{
            background: rgba(0,0,0,0.55);
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 800;
            align-self: flex-start;
        }}
        .poster-title {{
            font-size: 12px;
            font-weight: 800;
            line-height: 1.25;
            text-shadow: 0 1px 3px rgba(0,0,0,0.6);
        }}
        .tix-details {{
            flex: 1;
        }}
        .tix-title {{
            margin: 0 0 6px 0;
            font-size: 17px;
            font-weight: 800;
            color: #111827;
        }}
        .tix-rating-row {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 10px;
        }}
        .tix-stars-icon {{
            color: #f59e0b;
            font-size: 16px;
            letter-spacing: 1px;
        }}
        .tix-star-num {{
            color: #d97706;
            font-weight: 800;
            font-size: 14px;
        }}
        .tix-age-box {{
            background: #e5e7eb;
            color: #4b5563;
            font-size: 11px;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 4px;
        }}
        .tix-meta {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            margin-bottom: 10px;
        }}
        .tix-meta td {{
            padding: 2px 0;
            vertical-align: top;
        }}
        .tix-meta .lbl {{
            width: 75px;
            color: #9ca3af;
        }}
        .tix-meta .val {{
            color: #1f2937;
            font-weight: 500;
        }}
        .tix-pill-btn {{
            display: inline-block;
            border: 1px solid #d1d5db;
            border-radius: 999px;
            padding: 4px 14px;
            font-size: 12px;
            font-weight: 600;
            color: #374151;
            background: #ffffff;
        }}
        .tix-tabs {{
            display: flex;
            border-top: 1px solid #e5e7eb;
            border-bottom: 1px solid #e5e7eb;
        }}
        .tix-tab {{
            flex: 1;
            text-align: center;
            padding: 10px;
            font-size: 12px;
            font-weight: 700;
            color: #9ca3af;
            letter-spacing: 0.5px;
        }}
        .tix-tab.active {{
            color: #0b1a30;
            border-bottom: 2.5px solid #0b1a30;
        }}
        .tix-synopsis {{
            padding: 14px 18px;
            font-size: 13.5px;
            line-height: 1.5;
            color: #374151;
            background: #ffffff;
        }}
    </style>
</head>
<body>
<div class="container">
    <header>
        <h1>Sistem Rekomendasi Film & Series</h1>
        <p>Content-Based Filtering (TF-IDF & Cosine Similarity) dengan Filter Batas Usia</p>
    </header>

    <form method="GET" action="/" class="form-box">
        <div class="row">
            <div class="col">
                <label class="title-lbl">Tipe Tontonan</label>
                <select name="tipe">
                    <option value="Movie" {movie_selected}>Movie</option>
                    <option value="TV Show" {tv_selected}>TV Show</option>
                </select>
            </div>
            <div class="col">
                <label class="title-lbl">Usia Penonton (Tahun)</label>
                <input type="number" name="usia" min="1" max="100" value="{usia}" required>
            </div>
            <div class="col">
                <label class="title-lbl">Jumlah Rekomendasi (Top-N)</label>
                <input type="number" name="top_n" min="1" max="20" value="{top_n}" required>
            </div>
        </div>

        <label class="title-lbl">Pilih Genre (Bisa lebih dari satu)</label>
        <div class="genre-grid">
            {genre_checkboxes}
        </div>

        <button type="submit" name="search" value="1">Cari Rekomendasi</button>
    </form>

    {results_html}
</div>
</body>
</html>"""


class RecommenderHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        tipe = params.get("tipe", ["Movie"])[0]
        selected_genres = params.get("genres", ["Comedies"])
        usia = int(params.get("usia", ["17"])[0])
        top_n = int(params.get("top_n", ["5"])[0])
        searched = "search" in params

        results = None
        if searched:
            results = get_recommendations(tipe, selected_genres, usia, top_n=top_n)

        page = render_page(tipe, selected_genres, usia, top_n, results, searched)

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page.encode("utf-8"))

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    url = f"http://127.0.0.1:{PORT}"
    print(f"Aplikasi berjalan di: {url}")
    print("Tekan Stop / Ctrl+C untuk menghentikan server.")
    webbrowser.open(url)
    server = HTTPServer(("127.0.0.1", PORT), RecommenderHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer berhasil dihentikan.")
        server.server_close()
