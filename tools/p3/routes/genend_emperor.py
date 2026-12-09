import sys

# fight_emperor_t.route as the early phase; once the Empress is dead the hero follows an unrolled sequence of casts on the first foe (the Emperor)
# actions: A Agi, B Bash, T Tarunda. Skill list [Bash, Agi, Tarunda] wraps; the cursor is tracked statically.
ORDER = ['B', 'A', 'T']

def move(frm, to):
    i, j = ORDER.index(frm), ORDER.index(to)
    d = (j - i) % 3
    if d == 0:
        return []
    return ['down'] if d == 1 else ['up']

def cast(frm, to):
    out = ['press cross', 'sleep 40']
    for m in move(frm, to):
        out += ['press %s' % m, 'sleep 14']
    out += ['press cross', 'sleep 30', 'press cross', 'sleep 90']
    return out

def chain(tag, start, seq):
    L = []
    cur = start
    for k, a in enumerate(seq + ['A'] * 1):
        L.append('label %s_%d' % (tag, k))
        L += ['talk idle=60 until battle=command or battle=allout or nobattle timeout=20000',
              'goto done if nobattle',
              'goto %s_ao%d if battle=allout' % (tag, k),
              'goto %s_pn%d if herobad' % (tag, k)]
        if k == len(seq):
            L.append('goto sA')  # the tail: the plain policy again, cursor on Agi
            # (never reached with the cursor elsewhere: the last action of the sequence is forced to A)
        L += cast(cur, a)
        cur = a
        if k < len(seq):
            L.append('goto %s_%d' % (tag, k + 1))
        L += ['label %s_ao%d' % (tag, k), 'press cross', 'sleep 100', 'goto %s_%d' % (tag, k),
              'label %s_pn%d' % (tag, k), 'include fight_emperor_panic.route', 'goto %s_%d' % (tag, k)]
    return L

def build(seq):
    # force the last action to A so the cursor is on Agi at the tail
    seq = list(seq)
    seq[-1] = 'A'
    import os
    base = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fight_emperor_base.route'), newline='').read().split('\n')
    out = []
    for l in base:
        out.append(l)
    txt = '\n'.join(out)
    # the three early-phase states: when the Empress is dead go to the unrolled chain of the matching cursor
    for st, tag in (('A', 'eA'), ('B', 'eB'), ('T', 'eT')):
        old = 'label s%s\ntalk idle=60 until battle=command or battle=allout or nobattle timeout=20000\ngoto done if nobattle\n' % st
        assert txt.count(old) == 1, st
        new = old + 'goto %s_0 if battle=command or herobad\n' % tag if False else old
        txt = txt.replace(old, new, 1)
    # jump rules: in each state, after the allout and panic checks, the line "goto bash_X if efoe257" is followed by "goto agi_X": make the latter a jump into the chain
    for st, tag in (('A', 'eA'), ('B', 'eB'), ('T', 'eT')):
        old = 'goto bash_%s if efoe257\ngoto agi_%s\n' % (st, st)
        assert txt.count(old) == 1, st
        txt = txt.replace(old, 'goto bash_%s if efoe257\ngoto %s_0\n' % (st, tag), 1)
    chains = []
    for st, tag in (('A', 'eA'), ('B', 'eB'), ('T', 'eT')):
        chains += chain(tag, st, seq)
    # the chains start with their own talk (the state's talk already waited for the command: it returns at once)
    txt = txt.replace('label done\n', '\n'.join(chains) + '\nlabel done\n') if txt.rstrip().endswith('label done') else txt + '\n' + '\n'.join(chains)
    return txt

if __name__ == '__main__':
    # python genend_emperor.py AABBABBTBA > lib/fight_emperor.route   (the header comment of the committed file is kept by hand)
    seq = sys.argv[1]
    print(build(list(seq)))
