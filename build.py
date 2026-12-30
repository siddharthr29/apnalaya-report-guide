#!/usr/bin/env python3
"""Reads an Avni metadata export folder and writes data.js for the report-download guide.
usage: python3 build.py "<export folder>" """
import json, glob, os, sys
src = sys.argv[1]
L = lambda f: json.load(open(os.path.join(src, f)))
live = lambda x: not (x.get('voided') or x.get('isVoided'))
def opnames(f, key):  # the web app lists operational names, and only types that have one
    return {i[key]['uuid']: i['name'] for i in next(iter(L(f).values())) if live(i)}
SN, PN, EN = opnames('operationalSubjectTypes.json', 'subjectType'), opnames('operationalPrograms.json', 'program'), opnames('operationalEncounterTypes.json', 'encounterType')
FORMS = {}
for p in glob.glob(os.path.join(src, 'forms', '*.json')):
    f = json.load(open(p)); FORMS[f['uuid']] = f
def fields(m):
    f = FORMS.get(m['formUUID'])
    if not f: return []
    out = []
    for g in sorted(filter(live, f['formElementGroups']), key=lambda g: g.get('displayOrder', 0)):
        fs = [e['name'] for e in sorted(filter(live, g['formElements']), key=lambda e: e.get('displayOrder', 0))]
        if fs: out.append([g['name'], fs])
    return out
fm = [m for m in L('formMappings.json') if live(m)]
skipped, subjects = [], []
for s in filter(live, L('subjectTypes.json')):
    if s['uuid'] not in SN: continue
    ms = [m for m in fm if m['subjectTypeUUID'] == s['uuid']]
    one = lambda t, pu=None: next(({'form': m['formName'], 'fields': fields(m)} for m in ms if m['formType'] == t and m.get('programUUID') == pu), None)
    def visits(t, pu=None):
        out = []
        for m in ms:
            if m['formType'] != t or m.get('programUUID') != pu: continue
            if m.get('encounterTypeUUID') not in EN: skipped.append(m['formName']); continue
            out.append({'name': EN[m['encounterTypeUUID']], 'form': m['formName'], 'fields': fields(m)})
        return out
    progs = [{'name': PN[p['uuid']], 'enrol': one('ProgramEnrolment', p['uuid']), 'exit': one('ProgramExit', p['uuid']), 'visits': visits('ProgramEncounter', p['uuid'])}
             for p in L('programs.json') if p['uuid'] in PN and any(m.get('programUUID') == p['uuid'] for m in ms)]
    subjects.append({'name': SN[s['uuid']], 'type': s['type'], 'group': bool(s.get('group')), 'reg': one('IndividualProfile'), 'programs': progs, 'general': visits('Encounter')})
open('data.js', 'w').write('window.AVNI_DATA=' + json.dumps(subjects, ensure_ascii=False, separators=(',', ':')) + ';')
n = sum(1 + len(s['general']) + sum(1 + len(p['visits']) for p in s['programs']) for s in subjects) + sum(s['group'] for s in subjects)
assert n > 50 and all(s['reg'] for s in subjects), 'export looks incomplete'
print(len(subjects), 'subject types,', n, 'downloads; not in the export screen (no encounter type name):', skipped)
