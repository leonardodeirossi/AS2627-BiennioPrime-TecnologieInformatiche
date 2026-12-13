# ==============================================================================
# Makefile per la gestione delle lezioni LaTeX Beamer (Corso TINF-01)
# ==============================================================================

ROOT_DIR      := $(CURDIR)
BUILD_DIR     := $(ROOT_DIR)/build
TEMPLATE_DIR  := 99_Template
TEMPLATE_NAME := document
SYNC_SCRIPT   := $(TEMPLATE_DIR)/sync_template.py

PYTHON        := python3
LATEXMK       := latexmk
LATEXMK_FLAGS := -lualatex -synctex=1 -interaction=nonstopmode -file-line-error -outdir="$(BUILD_DIR)"

# Estensioni dei file temporanei rimossi dopo la compilazione (mantiene .pdf e .synctex.gz)
TEMP_EXTS := aux bbl blg idx ind ilg lof lot out toc acn acr alg glg glo gls \
             fls log fdb_latexmk snm nav vrb run.xml dvi xdv

# Rileva automaticamente le lezioni: cartelle <Nome> che contengono <Nome>/<Nome>.tex
LESSONS_ALL := $(sort $(patsubst %/,%,$(foreach d,$(filter-out $(TEMPLATE_DIR)/ build/ fonts/,$(wildcard */)),$(if $(wildcard $(d)$(patsubst %/,%,$(d)).tex),$(d),))))

.PHONY: all build template new sync sync-check list clean distclean help _clean-job $(LESSONS_ALL)

# Compila una sorgente LaTeX nella cartella build/ e pulisce i file temporanei di quel job
define compile_tex
	@mkdir -p "$(BUILD_DIR)"
	@echo "==> Compilazione $(1)/$(2).tex -> build/$(2).pdf"
	@cd "$(1)" && $(LATEXMK) $(LATEXMK_FLAGS) "$(2).tex"
	@$(MAKE) --no-print-directory _clean-job JOB="$(2)"
endef

# Target predefinito: compila tutte le lezioni
all:
	@if [ -z "$(LESSONS_ALL)" ]; then \
		echo "Nessuna lezione trovata. Crea la prima con: make new NAME=00_IntroduzioneCorso"; \
	else \
		for lesson in $(LESSONS_ALL); do \
			$(MAKE) --no-print-directory build LESSON="$$lesson" || exit 1; \
		done; \
		echo "==> Tutte le lezioni compilate in build/"; \
	fi

# Permette di invocare direttamente: make 00_IntroduzioneCorso
$(LESSONS_ALL):
	$(call compile_tex,$@,$@)

# Compila una singola lezione: make build LESSON=00_IntroduzioneCorso
build:
	@lesson="$(patsubst %/,%,$(LESSON))"; \
	if [ -z "$$lesson" ]; then \
		echo "Errore: specifica LESSON. Esempio: make build LESSON=00_IntroduzioneCorso" >&2; \
		exit 1; \
	fi; \
	if [ ! -f "$$lesson/$$lesson.tex" ]; then \
		echo "Errore: file '$$lesson/$$lesson.tex' non trovato." >&2; \
		exit 1; \
	fi; \
	$(MAKE) --no-print-directory _compile-lesson LESSON="$$lesson"

.PHONY: _compile-lesson
_compile-lesson:
	$(call compile_tex,$(LESSON),$(LESSON))

# Compila il template di riferimento per anteprima rapida (build/document.pdf)
template:
	$(call compile_tex,$(TEMPLATE_DIR),$(TEMPLATE_NAME))

# Crea una nuova lezione a partire dal template:
#   make new NAME=01_Reti [TITLE="Reti di Calcolatori"] [SUBTITLE="Introduzione"]
new:
	@if [ -z "$(NAME)" ]; then \
		echo "Errore: specifica NAME. Esempio: make new NAME=01_Reti TITLE=\"Reti di Calcolatori\"" >&2; \
		exit 1; \
	fi
	@$(PYTHON) "$(SYNC_SCRIPT)" new "$(NAME)" \
		$(if $(TITLE),--title "$(TITLE)",) \
		$(if $(SUBTITLE),--subtitle "$(SUBTITLE)",)

# Allinea il template da 99_Template/document.tex su tutte le lezioni (o su LESSONS="...")
# e ricompila, salvo SYNC_ONLY=1
sync:
	@$(PYTHON) "$(SYNC_SCRIPT)" sync $(LESSONS)
	@if [ "$(SYNC_ONLY)" = "1" ]; then \
		echo "==> SYNC_ONLY=1: ricompilazione saltata."; \
	else \
		targets="$(if $(LESSONS),$(patsubst %/,%,$(LESSONS)),$(LESSONS_ALL))"; \
		if [ -n "$$targets" ]; then \
			for lesson in $$targets; do \
				$(MAKE) --no-print-directory build LESSON="$$lesson" || exit 1; \
			done; \
		fi; \
	fi

# Verifica quali lezioni sono allineate o disallineate rispetto a 99_Template/document.tex
sync-check:
	@$(PYTHON) "$(SYNC_SCRIPT)" check $(LESSONS)

# Elenca le lezioni rilevate
list:
	@$(PYTHON) "$(SYNC_SCRIPT)" list

# Pulizia interna dei file temporanei di un singolo job
_clean-job:
	@for ext in $(TEMP_EXTS); do \
		rm -f "$(BUILD_DIR)/$(JOB).$$ext"; \
	done
	@rm -f "$(BUILD_DIR)/$(JOB)-blx.bib"

# Pulisce tutti i file temporanei in build/ (mantiene .pdf e .synctex.gz)
clean:
	@if [ -d "$(BUILD_DIR)" ]; then \
		for ext in $(TEMP_EXTS); do \
			rm -f "$(BUILD_DIR)"/*.$$ext; \
		done; \
		rm -f "$(BUILD_DIR)"/*-blx.bib; \
	fi
	@echo "==> File temporanei rimossi da build/ (mantenuti .pdf e .synctex.gz)."

# Rimuove tutto il contenuto di build/ inclusi i PDF e .synctex.gz
distclean:
	@if [ -d "$(BUILD_DIR)" ]; then \
		rm -rf "$(BUILD_DIR)"/*; \
	fi
	@echo "==> Cartella build/ svuotata completamente."

help:
	@echo "Comandi disponibili:"
	@echo "  make                                       Compila tutte le lezioni in build/"
	@echo "  make <NomeLezione>                         Compila una singola lezione"
	@echo "  make build LESSON=<NomeLezione>            Compila una singola lezione"
	@echo "  make template                              Compila 99_Template/document.tex (anteprima)"
	@echo "  make new NAME=<Nome> [TITLE=...] [SUBTITLE=...]"
	@echo "                                             Crea una nuova lezione dal template"
	@echo "  make sync                                  Allinea tutte le lezioni al template e ricompila"
	@echo "  make sync LESSONS=\"L1 L2\"                  Allinea e ricompila solo le lezioni indicate"
	@echo "  make sync SYNC_ONLY=1                      Allinea i .tex senza ricompilare"
	@echo "  make sync-check [LESSONS=\"L1 L2\"]          Verifica quali lezioni sono disallineate"
	@echo "  make list                                  Elenca le lezioni trovate"
	@echo "  make clean                                 Pulisce i file temporanei in build/ (tiene .pdf/.synctex.gz)"
	@echo "  make distclean                             Svuota completamente build/"
