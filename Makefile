# Thin wrappers around ./lab, for people who expect make.
.PHONY: setup serve test progress workshop diagrams check

setup:
	./lab setup

serve:
	./lab serve

test:
	./lab test

progress:
	./lab progress

workshop:
	./lab workshop

diagrams:
	python3 tools/diagrams.py

# make check M=01
check:
	./lab check $(M)
