"""Decides which of a person's own words may leave the computer on a card.

The words someone types far more than their AI does are, very often, names: a client, a colleague, a private project. Nobody can
list every name, so this works the other way round. Only words on the lists below are shown. The rest are held back until the
person allows them with "show" in config.json. Adding words is welcome, but never a name of a person, company or place, and
nothing about health, money, religion, family or love life.
"""
import re
import unicodedata
from functools import lru_cache

EVERYDAY = set("""ok okay yes yep nope nah hmm wait actually
basically honestly literally kinda gonna wanna tho thru somehow stuff bit little oh hey hello hi again continue keep explain
simple simpler short shorter longer better fix help wonder feel seem gotta ah ugh omg fr ngl tbh sir mate pretty quite real
super hãy thôi nha nhé vậy ừ""".split())
MORE = set("""won't isn't wasn't weren't aren't hasn't haven't wouldn't shouldn't couldn't what's who's how's there're they're they've
we've you've you'll we'll he's she's i'd you'd u ur ya yo yea yup ye yess alright sure fine whatever anyway anyways lowkey highkey
bruh sus bet cooked cook goated rizz bussin mid meh oops whoa yay duh eh huh damnit dang gosh rn imo imho btw fyi asap tldr aka etc
kindly dear cheers doggo gnarly adulting vibe vibes vibing chill crazy insane weird funny silly dumb smart clever lazy fast faster
fastest slow slower quick quickly slowly easy easier hard harder big bigger small smaller huge tiny long full empty clean cleaner
dirty good best worst correct incorrect true false same different similar similarly exact exactly almost nearly roughly
maybe perhaps probably definitely certainly obviously clearly simply seriously finally eventually suddenly immediately currently
recently already always never often sometimes usually once twice today tomorrow yesterday tonight morning evening night day days
week weeks month months year years hour hours minute minutes second seconds time times later sooner early late soon ago moment
begin start started starting stop stopped stopping finish finished end ended ending done doing does open opened close closed
move moved moving run running ran walk go goes gone come comes came coming bring back leave left stay turn show shows showing
hide hidden see seen saw watch listen hear read reading write writing written wrote rewrite type typing typed talk tell told ask
asked asking answer reply speak repeat remember forget forgot learn teach understand understood know known knew mean means meant
think thinking thought thoughts guess believe hope wish expect prefer decide choose chosen pick picked care worry trust doubt
work works worked working play test break breaks breaking broke build building built create created creating making makes add added
adding remove removed removing delete deleted deleting drop dropped keep keeping kept save saved saving change changed changes
changing update updated updates updating replace replaced improve improved improving polish tweak tweaks adjust check checked
checking recheck verify confirm confirmed review reviewed compare find finding found search searching look looks looking lookup
copy pasted paste cut split join combine merge merged separate group sort sorted order list lists count number numbers name names
word words line lines page pages text title titles picture pictures image images photo video sound music colour color colours
colors font fonts size sizes width height top bottom middle center left right side corner space gap edge inside outside above below
under between across around near far next previous last part parts piece pieces step steps stage phase plan plans planning idea
ideas goal goals reason reasons problem problems issue issues mistake mistakes error errors question questions answer answers
example examples detail details note notes rule rules point points case cases kind sort type types version versions option options
choice choices result results thing everything whole half most least enough extra spare please appreciate thankful careful
carefully proper properly proof honest nicely well better worse bored tired excited happy sad mad angry confusing annoying boring
interesting cool cute ugly pretty beautiful fancy plain loud quiet bright dark light wild magic boom nuke cursed blessed haunted
pop gremlin goblin wizard robot robots human humans slop garbage trash junk mess messy spaghetti banger lets let us our ours yours
everybody everyone anyone someone nobody somebody person people user users""".split())
CODING = set("""app apps api apis code codes coding codebase bug bugs buggy debug debugging feature features function functions
method methods class classes object objects variable variables constant constants parameter parameters argument arguments string
strings integer boolean array arrays dict dictionary map maps set sets loop loops recursion async await promise promises thread
threads callback hook hooks event events state states props component components module modules package packages library libraries
framework dependency dependencies import imports export exports install installed installing uninstall upgrade downgrade config
configs configuration setting settings env environment script scripts command commands terminal shell bash zsh cli gui ui ux
frontend backend fullstack server servers serverless cloud host hosting deploy deployed deploying deployment
rollback release releases production staging prod dev local localhost remote repo repos repository branch branches commit commits
committed push pushed pushing pull pulled fetch rebase stash diff diffs conflict conflicts tag tags fork clone git
gitignore readme docs documentation doc comment comments todo todos lint linter linting format formatter formatting indent tabs
spaces semicolon refactor refactored refactoring cleanup rename abstraction architecture design pattern patterns interface
interfaces schema schemas model models database databases db table tables column columns row rows index query queries sql join
migration migrations cache cached caching redis postgres sqlite mysql mongo json yaml toml csv xml html css scss tailwind
javascript typescript python rust golang java kotlin swift php ruby scala haskell dart lua cpp react vue svelte angular nextjs
node npm pnpm yarn bun deno vite webpack django flask fastapi rails flutter docker dockerfile kubernetes container containers
compose nginx linux ubuntu windows macos android ios browser chrome firefox safari website websites web site page url urls link
links route routes router routing endpoint endpoints request requests response responses header headers body cookie cookies
session sessions token tokens auth authentication login logout signup oauth jwt permission permissions role roles security
webhook websocket socket stream streaming queue worker workers job jobs cron task tasks batch pipeline pipelines workflow
workflows ci cd action actions runner build builds builder compile compiled compiler bundle bundler minify source target output
input inputs outputs log logs logging trace stack stacktrace crash crashed crashes exception exceptions throw catch try fail
failed failing fails failure failures pass passes passed passing success timeout retry retries unit integration regression
coverage mock mocks fixture fixtures assert flaky snapshot snapshots benchmark performance optimise optimize optimised optimized
memory leak cpu gpu latency speed scale scaling load loading loader spinner button buttons form forms field fields modal dialog
dropdown menu navbar sidebar footer header card cards grid flex layout margin padding border radius shadow gradient icon icons
animation animations transition theme themes darkmode responsive mobile desktop tablet screen screens viewport pixel pixels canvas
svg png jpg pdf markdown template templates placeholder default defaults null undefined nan none boolean true false zero one regex
parse parser parsing serialize encode decode encoding utf unicode emoji file files folder folders directory path paths filename
zip upload uploads download downloads sync backup restore data dataset datasets training train inference prompt prompts prompting
agent agents subagent subagents swarm ai llm llms chatbot bot bots mcp context embedding embeddings vector rag eval evals tool
tools skill skills claude codex gemini chatgpt gpt cursor copilot grok antigravity opus sonnet haiku ultrathink oneshot yolo
hardcode hardcoded hack hacky workaround boilerplate scaffold prototype mvp demo sandbox plugin plugins extension extensions
widget dashboard chart charts graph graphs diagram diagrams game games sprite level player score pixel physics simulation""".split())
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")


def private_names(sessions, github):
    """Private repos, and folders that are not one of the person's public repos."""
    repos = (github or {}).get("repos", [])
    public = {r["name"].lower() for r in repos if not r["private"]}
    return {r["name"] for r in repos if r["private"]} | {s["project"] for s in sessions if s["project"] and s["project"].lower() not in public}


def _pattern(names, shortest=3):
    """Finds the names however they are spaced: "acme-billing" and "acmebilling" are also "Acme Billing"."""
    letters = [re.findall(r"[^\W_]", unicodedata.normalize("NFC", n)) for n in names]
    found = [(r"[\W_]*" if len(x) > 3 else "").join(map(re.escape, x)) for x in letters if len(x) >= shortest]
    return re.compile(rf"(?<![^\W_])(?:{'|'.join(found)})(?![^\W_])", re.I) if found else None


@lru_cache(maxsize=None)
def _one(name):
    return _pattern([name], shortest=2)  # "Vy" is a name too


def mentions(text, names):
    text = unicodedata.normalize("NFC", text)
    return [n for n in names if (p := _one(n)) and p.search(text)]


def may_show(ordinary, names, show=(), exclude=()):
    """A test for one word or short prompt: every word is ordinary or allowed, and together they are no private name."""
    allowed = {w for x in show for w in _WORD.findall(x.lower())}
    hidden, never = _pattern([n for n in names if n.lower() not in {x.lower() for x in show}]), [x.lower() for x in exclude if x]
    return lambda text: (all(len(w) < 2 or w in ordinary or w in allowed for w in _WORD.findall(text.lower()))
                         and not (hidden and hidden.search(text)) and not any(x in text.lower() for x in never))
