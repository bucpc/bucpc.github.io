# bucpc.github.io

Website of the Boston University Competitive Programming Club → **https://bucpc.github.io**

## I want to…

| …do this | Edit this file |
|---|---|
| Join the leaderboard | [`data/members.yml`](data/members.yml): add your name and Codeforces handle |
| Add a competition | [`data/competitions.yml`](data/competitions.yml) (+ up to 5 photos in `photos/<id>/`) |
| Add or update an alumnus | [`data/alumni.yml`](data/alumni.yml), or alumni can use the Google Form linked on the site |
| Add a training site | [`data/training.yml`](data/training.yml) |
| Add another BU club | [`data/clubs.yml`](data/clubs.yml) |
| Edit the FAQ / beginner roadmap | [`data/faq.yml`](data/faq.yml) / [`data/roadmap.yml`](data/roadmap.yml) |
| Change the Discord link, email, course or sponsor text | [`site.yml`](site.yml) |

Each file explains its fields at the top. Not a member of the org? Click the
pencil icon on the file and GitHub will turn your edit into a pull request.

**Officers:** see [MAINTAINING.md](MAINTAINING.md) for the checklist.

## How it works

```
site.yml, data/*.yml, photos/   ← the content (the only things you edit)
templates/, static/style.css    ← layout and design
scripts/build.py                ← turns content + templates into _site/
scripts/update_leaderboard.py   ← daily: Codeforces → data/leaderboard.json
scripts/resize_photos.py        ← shrinks photos and strips GPS data
.github/workflows/site.yml      ← runs all of the above and publishes to GitHub Pages
```

Leaderboard: *most improved over the last 180 days* = current Codeforces rating minus
the rating at the start of the semester. Only members with a rated contest this
semester are ranked. Details are at the top of `scripts/update_leaderboard.py`.

## Preview locally

```bash
pip install -r requirements.txt
python scripts/build.py
python -m http.server -d _site 8000    # open http://localhost:8000
```
