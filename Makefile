PY ?= python

.PHONY: data ingest nightly eval export app demo test all deploy

data:      ## generate 9 synthetic clinic-days + ground truth
	$(PY) -m generator.run

ingest:    ## stage 0 is part of nightly; kept as an alias
	$(PY) -m pipeline.nightly --variants A

nightly:   ## run variants A-D (B-D need ANTHROPIC_API_KEY or a warm cache)
	$(PY) -m pipeline.nightly --variants A,B,C,D

eval:      ## manual-audit sample + reports/eval.md + reports/where_it_breaks.md
	$(PY) -c "from eval.manual_audit import build_sample; build_sample()"
	$(PY) -m eval.report

export:    ## write web/data/*.json for the app
	$(PY) -m pipeline.export_web

app:       ## serve the app at http://localhost:8765
	$(PY) -m http.server 8765 --directory web

demo: eval export app

test:
	$(PY) -m pytest -q

all: data nightly eval export test

deploy:    ## publish web/ to Vercel
	vercel deploy --prod --yes
