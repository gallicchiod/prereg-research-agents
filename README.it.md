# prereg-research-agents — fare ricerca quantitativa con agenti senza ingannarsi

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24624347.svg)](https://doi.org/10.5281/zenodo.24624347)

Ricerca sui metodi per fare ricerca quantitativa con agenti separati e piani sigillati, svolta da Dennis Gallicchio, chiusa nel novembre 2026.

**Che cosa è stato fatto.** Questo strumento è stato estratto da uno studio, svolto fino al novembre 2026, sulle possibilità di un
privato sui future micro. Trasforma il metodo a cui quello studio è arrivato in un piccolo pacchetto Python generico e
in un plugin per Claude Code: validazione dei piani sigillati (sha256 e ora UTC, verificati all'inizio e alla fine di
ogni corsa), ipotesi nulle che ripetono l'intera selezione dentro ogni replica, potenza per simulazione, correzione di
Holm sul registro cumulato di tutte le prove fatte su un perimetro, un registro che si allunga solo in coda, costi da
un solo file sorgente con una scansione del repository che si blocca se trova un costo scritto a mano, e un controllo della
causalità che copre i prezzi d'ingresso e d'uscita, non solo i segnali. Il plugin porta il flusso di lavoro in 6 skill
e 5 agenti con contesti separati (un proponente che non vede mai i risultati, un esecutore che non vede né la bozza né
il periodo tenuto chiuso, un validatore che ricalcola dai file grezzi con codice proprio). Ci sono due esempi
completi: uno interamente sintetico, uno su dati pubblici scaricati al momento della corsa.

**Conclusioni principali.** Nello studio il metodo ha funzionato soprattutto come rete di sicurezza, più che come
prevenzione: in un registro degli errori degli agenti precedente (16-18/09/2026, con
un'altra organizzazione dei ruoli), 55 righe su 65 indicano come scopritore l'agente di validazione; gli errori più
recenti dell'elenco numerato (un'ipotesi nulla diversa da quella sigillata, un canarino cambiato dall'esecutore senza
emendamento, un test sigillato che non copriva la funzione sbagliata) sono stati scoperti dopo, e per la prima
(voce 41) l'elenco non dice da chi. Altri errori mostrano che la procedura non si fa
rispettare da sola (documenti troncati da una modifica automatica, scelte di metodo prese dopo aver visto i conteggi).
Secondo i documenti del progetto nessuno di questi errori ha cambiato la conclusione di una prova, anche se alcuni hanno
cambiato lo stato di una misura. Diverse linee dello studio sono state chiuse perché nessuna prova poteva arrivare a
una potenza sufficiente, invece di essere eseguite lo stesso. Nei due esempi di questo repository, quello sintetico
distingue un effetto piantato dalla sua assenza (CONFIRMED contro FALSIFIED), e quello sui fattori pubblici è stato
chiuso INVALID dai propri canarini prima che si aprisse la finestra di prova. Lo strumento non trova strategie; impedisce
alcuni dei modi in cui chi fa ricerca, persona o agente, può ingannarsi.

> **Repository collegati**
> [`retail-futures-edge-study`](https://github.com/gallicchiod/retail-futures-edge-study): lo studio da cui nasce
> questo strumento: rapporto, registro delle prove, errata, codice delle due fasi (catena LSTM e pipeline a stadi
> con piani sigillati), nessun dato.

Versione inglese (di riferimento): [`README.md`](README.md).

## Avvio rapido

```bash
git clone https://github.com/gallicchiod/prereg-research-agents && cd prereg-research-agents
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest -q                                      # 104 test, senza rete
.venv/bin/python examples/synthetic_momentum/run_example.py       # tutto il metodo su dati sintetici, pochi secondi
claude --plugin-dir .                                              # carica skill e agenti in Claude Code
```

L'esempio finisce con due verdetti, uno per mondo sintetico: `no_effect: FALSIFIED` e `planted_effect: CONFIRMED`.

## A che cosa serve

L'idea: scrivere e sigillare l'ipotesi, il null, la potenza e la fonte dei costi *prima* di toccare i dati; eseguire
con una pipeline causale; correggere per **tutte** le prove mai fatte sullo stesso perimetro; e lasciare che un ruolo
separato ricalcoli tutto dai file grezzi prima che si emetta un verdetto. Il pacchetto controlla una pipeline di
ricerca dall'esterno; il plugin dà agli agenti i ruoli e gli elenchi di controllo per seguire questa disciplina.

## Da quale ricerca nasce

Il metodo è stato costruito, errore dopo errore, durante lo studio indicato sopra (future micro su Nasdaq 100, S&P 500
e oro ai costi di un privato, chiuso nel novembre 2026 senza trovare un vantaggio netto). Il codice dello studio resta
con lo studio; questo repository è una riscrittura generica dello strato di validazione e delle definizioni degli
agenti, senza percorsi, strumenti o costi del progetto. Il [rapporto dello studio](https://github.com/gallicchiod/retail-futures-edge-study/blob/main/report/RAPPORTO_DI_RICERCA.md) (sezioni 6 e 7) spiega perché esiste
ogni regola; questo repository porta solo le regole.

## Che cosa contiene

### Pacchetto Python `prereg_validation`

| modulo | che cosa |
|---|---|
| `walkforward` | pieghe walk-forward espandenti o mobili, con embargo ed eliminazione delle etichette sovrapposte |
| `nulls` | null a permutazione o a inversione di segno per blocchi (sessione, giorno), con semi (`SeedSequence.spawn`); `reselection_null` è costruito perché **tutta** la selezione e la valutazione si ripetano in ogni replica (il codice controlla che la funzione di selezione sia chiamata una volta per replica, non che cosa fa); p esatto con la correzione +1 |
| `power` | potenza per simulazione, effetto minimo rilevabile, campione necessario |
| `holm` | Holm a passi, e Holm **cumulato** su un registro CSV di tutte le prove di un perimetro dichiarato (le prove mai eseguite contano con p = 1; le righe marcate `outside_cumulative_n` escono dall'N solo con un motivo scritto e sono riportate; parità trattate in modo deterministico) |
| `ledger` | registro CSV che si allunga solo in coda, una riga per prova, controllo dello schema, costruzione da `results.json` |
| `costs` | libro dei costi in un solo file (JSON), lettore che rifiuta prezzi fuori banda, scansione del repository che si ferma sui costi scritti a mano |
| `causality` | ammissibilità dei prezzi d'ingresso e d'uscita di una tabella di operazioni contro una tabella di barre, canarino veggente a due lati, controllo di parità su prezzi **e** P&L |
| `seal` | sigillo sha256 di un piano con ora UTC; verificato all'inizio e alla fine di una corsa; manifest della corsa |
| `verdict` | vocabolario CONFIRMED / FALSIFIED / INCONCLUSIVE / INVALID e una tabella di decisione deterministica |

Riga di comando: `python -m prereg_validation {seal,verify,holm,ledger-check,cost-check,causality-check}` (installata
anche come `prereg-validation`).

### Plugin per Claude Code

| skill (`skills/`) | agenti (`agents/`) |
|---|---|
| `sealed-plan`, `run-launch`, `causal-audit`, `cumulative-holm`, `campaign-close`, `stage-cycle` | `proposer`, `executor`, `validator`, `archivist`, `critical-reviewer` |

I tre ruoli principali hanno **contesti separati**: il proponente non vede mai i risultati; l'esecutore non vede né la
bozza né il periodo tenuto chiuso; il validatore ricalcola dai file grezzi con codice proprio, ha il veto e non propone
mai la prova successiva. L'archivista tiene la storia e la documentazione solo in aggiunta; il revisore critico rilegge
un lavoro finito e riferisce i difetti con file e riga, senza giudizio di merito. Skill e agenti sono scritti in
inglese.

### Il registro

Una riga per prova, colonne `trial_id, date, campaign, instrument, variant, params, seed, data_hash, metric, p_value,
status, source, outside_cumulative_n`. Una prova che il piano conta ma non esegue ha `status = counted_not_executed`
e p vuoto, ed entra nell'N cumulato con p = 1. L'ultima colonna di solito è vuota; una riga esce dall'N solo se lì porta
un motivo scritto (per esempio un conto di potenza registrato nel registro), e l'uscita di Holm elenca ognuna di queste
righe. I registri scritti con la versione 0.1.0 non hanno l'ultima colonna e vengono rifiutati con l'indicazione di
come aggiornarli (vedi `CHANGELOG.md`).

## Installazione

```bash
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest -q
```

Servono Python 3.10+, numpy 1.24+, pandas 2.0+ (pytest 7.4+ per i test). I test non usano la rete.

### Installare il plugin

Verificato con Claude Code 2.1.294.

- **Per una sessione**, da qualunque cartella: `claude --plugin-dir /percorso/di/questo/repo`. Le skill compaiono come
  `prereg-research-agents:<skill>` e gli agenti come `prereg-research-agents:<agente>`.
- **Installazione permanente**: il repository contiene anche un manifest di marketplace
  (`.claude-plugin/marketplace.json`). Si aggiunge con `claude plugin marketplace add <percorso-o-repo>` e poi
  `claude plugin install prereg-research-agents@prereg-research-agents-marketplace` (controllare con
  `claude plugin --help` sulla propria versione).
- **Controllo** dei manifest e dei componenti: `claude plugin validate . --strict`.

## Un esempio completo, dall'inizio al verdetto (senza dati a pagamento)

`examples/synthetic_momentum/` esegue tutto il metodo su barre sintetiche da un minuto, con semi fissi, di uno
strumento immaginario. Un comando, una decina di secondi, senza rete:

```bash
python examples/synthetic_momentum/run_example.py          # scrive in examples/synthetic_momentum/out/
```

Che cosa succede, in quest'ordine (dettagli in `examples/synthetic_momentum/README.md`):

1. **Costi.** `costs_example.json` è l'unico posto dove vivono i costi (numeri sintetici, strumento `EXAMPLE`). Il
   libro dei costi si controlla e la cartella si scansiona in cerca di costi scritti a mano; se uno dei due fallisce,
   la corsa si ferma.
2. **Potenza, prima di ogni dato.** Il generatore si simula con l'effetto che il piano vuole rilevare, il null a
   riselezione si costruisce una volta e si calcola la potenza contro la soglia di Holm del rango 1 *cumulata*.
3. **Piano, sigillato.** `out/plan.md` si scrive con quei numeri e si sigilla (`plan.md.seal.json`).
4. **Dati e corsa.** Solo ora si generano le barre (due mondi: con e senza un effetto piantato). La corsa verifica il
   sigillo, registra l'impronta dei dati, esegue il **canarino a due lati**, poi la regola congelata (sei varianti,
   una selezione per piega) con il **null che riseleziona dentro ogni replica**.
5. **Controllo causale.** Ogni prezzo d'ingresso (`open[j+1]`) e d'uscita in `trades.csv` si confronta con le barre.
6. **Ricalcolo indipendente.** `recompute.py` non condivide codice con la regola: cerca i prezzi per ora nelle barre
   grezze, ricalcola i costi dal libro, e le due tabelle si confrontano su prezzi *e* P&L.
7. **Registro e Holm cumulato.** I due p dichiarati si aggiungono a un registro che contiene già 20 prove sintetiche
   precedenti (4 mai eseguite); Holm si applica sull'N cumulato di 22.
8. **Verdetto.** `out/<mondo>/VERDICT.md`: il mondo senza effetto è **FALSIFIED**, quello con l'effetto piantato è
   **CONFIRMED** (corsa di riferimento: p primario 0,1460 contro 0,0005; il secondo è il p più piccolo che un null da
   1 999 estrazioni può dare). Entrambi sono test in `tests/test_example.py`.

### Secondo esempio: una replica su dati pubblici, fermata dai suoi canarini

`examples/french_factors/` applica il metodo ai rendimenti dei fattori valore, redditività e momento della Kenneth R.
French Data Library, al netto delle commissioni degli ETF fattoriali, con una finestra di taratura separata fisicamente
dalla finestra di prova e un cancello di potenza che ferma la corsa prima di caricare la finestra di prova se l'effetto
dichiarato non si può rilevare. I dati si **scaricano al momento della corsa** (la prima volta serve la rete) e non sono
mai inclusi: `data/` e `out/` sono ignorati da git. Nella corsa registrata un canarino del livello del test (il tasso di falsi rifiuti) ha
fermato il test sigillato, un emendamento sigillato l'ha sostituito, e i canarini del livello e dell'effetto piantato
sono falliti di nuovo per due fattori su tre: l'esempio si è chiuso **INVALID**. È un esempio delle regole di arresto che funzionano,
non di un risultato; è una replica, non una scoperta, e non è un consiglio d'investimento. Vedi
`examples/french_factors/README.md` (in inglese); i suoi test senza rete usano una struttura di file sintetica.

## Principi

1. Prima si sigilla, poi si guarda. Un file sigillato non cambia; una modifica rende la corsa INVALID.
2. Tre ruoli con contesti separati; il validatore ha l'ultima parola e il veto.
3. Prezzi causali: una decisione al close della barra `j` si esegue a `close[j]` o `open[j+1]`, mai a `open[j]`.
4. Il null ripete tutta la selezione in ogni replica e conserva l'esposizione.
5. Si corregge per tutto ciò che è stato provato sul perimetro, comprese le prove contate e mai eseguite; una riga
   esce dal conto solo con un motivo scritto, e viene riportata.
6. Una sola fonte dei costi; un costo scritto altrove ferma tutto.
7. Errori duri, mai ripieghi silenziosi.

### Una trappola da conoscere

Una strategia netta lunga su un mercato che sale batte un null a inversione di segno centrato sullo zero per la sola
deriva, anche senza alcuna capacità di scegliere il momento. `nulls.exposure_neutral_mean` toglie la parte dovuta
all'esposizione statica, e un null che permuta le posizioni (non i rendimenti) conserva l'esposizione.
`tests/test_nulls.py::test_net_long_strategy_pitfall_documented` mostra entrambe le cose.

## Limiti: che cosa NON fa

- **Non trova strategie.** Controlla una misura; non suggerisce che cosa misurare.
- **Non è un motore di backtest**: la pipeline è la vostra; lo strumento la controlla dall'esterno.
- **Non è una fonte di dati**: non contiene dati di mercato. Il primo esempio è interamente sintetico; il secondo
  scarica dati pubblici al momento della corsa e non ne include nessuno.
- **Non garantisce guadagni.** Un verdetto CONFIRMED vuol dire «questa misura ha superato questi controlli», non «questo
  farà soldi». Il verdetto resta un'ipotesi di ricerca.
- **Non fa obbedire gli agenti.** Nello studio la procedura non si è fatta rispettare da sola: la maggior parte degli
  errori è stata trovata dopo da un altro ruolo, non impedita prima. La separazione dei ruoli è una rete di sicurezza,
  e funziona solo se il validatore ricalcola davvero dai file grezzi.
- La correzione cumulata vale quanto il registro: un'esplorazione mai registrata allarga l'N vero e non si vede.
- Le scelte statistiche sono **di parte** (p Monte Carlo esatto, Holm sul registro cumulato, potenza minima al 60 %,
  soglie dei canarini 4 e 3). Sono valori predefiniti su cui si può non essere d'accordo, ma il disaccordo va scritto in
  un piano sigillato, non deciso dopo aver visto i numeri.
- La scansione dei costi è un insieme di espressioni regolari: blocca una classe di errori, non ne dimostra l'assenza.
- **I verdetti sono più severi che nello studio.** `verdict` dà INVALID sotto il cancello di potenza. Nello studio le
  prove eseguite sotto il 60 % per ordine scritto dell'autore sono state giudicate INCONCLUSIVE (il sistema su MNQ
  all'8 %); lo strumento non riproduce quell'eccezione. Il suo registro ha colonne proprie: quello dello studio va
  convertito prima dell'uso.

## Citazione

Vedi [`CITATION.cff`](CITATION.cff).

## Licenza

Apache-2.0, vedi [`LICENSE`](LICENSE) e [`NOTICE`](NOTICE).
