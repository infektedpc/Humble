# Publishing this wiki

These pages mirror the GitHub wiki structure. They live in the
repository under `wiki/` so they are reviewed and tested with the
code (every runnable program here is a test). To publish them to
the repository wiki, once the wiki has been created in the GitHub
web UI (Wikis tab, create the first page), run:

```sh
git clone https://github.com/infektedpc/Humble.wiki.git
cp wiki/Home.md wiki/_Sidebar.md wiki/Getting-Started.md \
   wiki/Language-Tour.md wiki/Reference.md wiki/Contracts.md \
   wiki/Ownership.md wiki/Examples.md wiki/FAQ.md wiki/Roadmap.md \
   Humble.wiki/
cd Humble.wiki && git add . && git commit -m "Humble wiki" && git push
```

Do not copy this PUBLISHING.md file into the wiki.
