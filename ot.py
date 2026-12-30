"""Small helpers for writing OpenType layout tables directly with fontTools."""
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import otTables as T


def cov(glyphs, order):
    c = T.Coverage()
    c.glyphs = sorted(set(glyphs), key=order.__getitem__)
    return c


class Layout:
    def __init__(self, order):
        self.order = {g: i for i, g in enumerate(order)}
        self.lookups, self.sets, self._setix, self._cov = [], [], {}, {}

    def cov(self, glyphs):
        k = tuple(sorted(set(glyphs), key=self.order.__getitem__))
        if k not in self._cov:
            c = T.Coverage(); c.glyphs = list(k); self._cov[k] = c
        return self._cov[k]

    def markset(self, glyphs):
        k = tuple(sorted(set(glyphs), key=self.order.__getitem__))
        if k not in self._setix:
            self._setix[k] = len(self.sets); self.sets.append(k)
        return self._setix[k]

    def add(self, typ, subs, only=None, skip_bases=False, flag=0, ext=7):
        """only: glyphs (marks) visible to the lookup; every other mark is skipped."""
        L = T.Lookup()
        L.LookupFlag = flag | (0x10 if only is not None else 0) | (0x02 if skip_bases or only is not None else 0)
        if only is not None:
            L.MarkFilteringSet = self.markset(only)
        L.SubTable = []
        for s in subs:
            s.LookupType = typ
            if ext:
                e = (T.ExtensionSubst if ext == 7 else T.ExtensionPos)()
                e.Format = 1; e.ExtensionLookupType = typ; e.ExtSubTable = s; s = e
            L.SubTable.append(s)
        L.LookupType = ext or typ
        L.SubTableCount = len(L.SubTable)
        self.lookups.append(L)
        return len(self.lookups) - 1

    def rsub(self, mapping, back=(), ahead=()):
        """Reverse-chain substitution: glyph -> glyph if the context matches (nearest glyph first)."""
        s = T.ReverseChainSingleSubst(); s.Format = 1
        keys = sorted(mapping, key=self.order.__getitem__)
        s.Coverage = self.cov(keys)
        s.BacktrackCoverage = [self.cov(c) for c in back]; s.BacktrackGlyphCount = len(back)
        s.LookAheadCoverage = [self.cov(c) for c in ahead]; s.LookAheadGlyphCount = len(ahead)
        s.Substitute = [mapping[k] for k in keys]; s.GlyphCount = len(keys)
        return s

    def single(self, mapping):
        s = T.SingleSubst(); s.mapping = dict(mapping); return s

    def multi(self, mapping):
        s = T.MultipleSubst(); s.mapping = {k: list(v) for k, v in mapping.items()}; return s

    def liga(self, words):
        s = T.LigatureSubst(); s.ligatures = {}
        for comps, out in sorted(words.items(), key=lambda kv: -len(kv[0])):
            l = T.Ligature(); l.LigGlyph = out; l.Component = list(comps[1:]); l.CompCount = len(comps)
            s.ligatures.setdefault(comps[0], []).append(l)
        return s


def table(tag, layout, feature, indices, variations=None):
    t = newTable(tag); t.table = (T.GSUB if tag == 'GSUB' else T.GPOS)()
    t.table.Version = 0x00010001 if variations else 0x00010000
    f = T.Feature(); f.FeatureParams = None
    f.LookupListIndex = list(indices); f.LookupCount = len(indices)
    fr = T.FeatureRecord(); fr.FeatureTag = feature; fr.Feature = f
    fl = T.FeatureList(); fl.FeatureRecord = [fr]; fl.FeatureCount = 1
    ls = T.LangSys(); ls.LookupOrder = None; ls.ReqFeatureIndex = 0xFFFF
    ls.FeatureIndex = [0]; ls.FeatureCount = 1
    recs = []
    for tagname in ('DFLT', 'latn'):
        sc = T.Script(); sc.DefaultLangSys = ls; sc.LangSysRecord = []; sc.LangSysCount = 0
        r = T.ScriptRecord(); r.ScriptTag = tagname; r.Script = sc; recs.append(r)
    sl = T.ScriptList(); sl.ScriptRecord = recs; sl.ScriptCount = 2
    ll = T.LookupList(); ll.Lookup = layout.lookups; ll.LookupCount = len(layout.lookups)
    t.table.ScriptList, t.table.FeatureList, t.table.LookupList = sl, fl, ll
    if variations:
        fv = T.FeatureVariations(); fv.Version = 0x00010000; fv.FeatureVariationRecord = []
        for (axis, lo, hi), idx in variations:
            ct = T.ConditionTable(); ct.Format = 1; ct.AxisIndex = axis
            ct.FilterRangeMinValue, ct.FilterRangeMaxValue = lo, hi
            cs = T.ConditionSet(); cs.ConditionTable = [ct]; cs.ConditionCount = 1
            g = T.Feature(); g.FeatureParams = None; g.LookupListIndex = list(idx); g.LookupCount = len(idx)
            sr = T.FeatureTableSubstitutionRecord(); sr.FeatureIndex = 0; sr.Feature = g
            fs = T.FeatureTableSubstitution(); fs.Version = 0x00010000
            fs.SubstitutionRecord = [sr]; fs.SubstitutionCount = 1
            rec = T.FeatureVariationRecord(); rec.ConditionSet = cs; rec.FeatureTableSubstitution = fs
            fv.FeatureVariationRecord.append(rec)
        fv.FeatureVariationCount = len(fv.FeatureVariationRecord)
        t.table.FeatureVariations = fv
    return t


def gdef(layout, bases, marks, varstore=None):
    t = newTable('GDEF'); g = t.table = T.GDEF()
    g.Version = 0x00010003 if varstore else 0x00010002
    c = T.GlyphClassDef(); c.classDefs = {**{b: 1 for b in bases}, **{m: 3 for m in marks}}
    g.GlyphClassDef = c
    g.AttachList = g.LigCaretList = g.MarkAttachClassDef = None
    m = T.MarkGlyphSetsDef(); m.MarkSetTableFormat = 1
    m.Coverage = [cov(s, layout.order) for s in layout.sets]; m.MarkSetCount = len(m.Coverage)
    g.MarkGlyphSetsDef = m if layout.sets else None
    if varstore:
        g.VarStore = varstore
    return t
