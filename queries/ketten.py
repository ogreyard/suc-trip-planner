"""Auswertung 3: Ketten und Kategorien erkennen (McDonald's, Starbucks, WC …) und alles je Charger zusammenführen
Quelle:  keine Abfrage im Netz, nur daten/standorte.json, daten/umgebung/ und daten/preise.json
Aufruf:  python3 ketten.py
Ergebnis: daten/charger.json, das steht später im Planer

Neue Kette: unten in CH eine Zeile ergänzen und ketten.py sowie planer_bauen.py starten, neu laden ist nicht nötig."""
import math, os, re
from collections import Counter, defaultdict

from gemeinsam import alter_tage, lies, pfad, schreib

# Schlüssel (eindeutig, bleibt fest), Name, Kürzel, Gruppe, Muster für den Namen in OpenStreetMap (None = Kategorie), Länder (None = alle)
CH = [
 ('mcd', "McDonald's", 'McD', 'burger', r"mc ?donald", None),
 ('bk', 'Burger King', 'BK', 'burger', r"burger ?king", None),
 ('kfc', 'KFC', 'KFC', 'burger', r"\bkfc\b|kentucky fried", None),
 ('sub', 'Subway', 'SUB', 'burger', r"\bsubway\b", None),
 ('five', 'Five Guys', '5Guys', 'burger', r"five guys", None),
 ('quick', 'Quick', 'Quick', 'burger', r"^quick\b", ('BE', 'LU', 'FR')),
 ('otac', "O'Tacos", "O'Tacos", 'burger', r"o.?tacos", None),
 ('taco', 'Taco Bell', 'TacoB', 'burger', r"taco bell", None),
 ('febo', 'FEBO', 'FEBO', 'burger', r"\bfebo\b", ('NL',)),
 ('smul', 'Smullers', 'Smull.', 'burger', r"smullers", ('NL',)),
 ('kwal', 'Kwalitaria', 'Kwal.', 'burger', r"kwalitaria", ('NL',)),
 ('frit', 'Frituur / Friterie', 'Pommes', 'burger', r"frituur|friterie|friture|frietkot|frietje|snackbar|cafetaria", ('BE', 'NL', 'LU', 'FR')),
 ('lebu', 'Le Burger', 'LeBurg.', 'burger', r"\ble burger\b", None),
 ('burgi', 'Burgerista', 'Burgst.', 'burger', r"burgerista", None),
 ('nord', 'Nordsee', 'NOR', 'burger', r"\bnordsee\b", None),
 ('popy', 'Popeyes', 'Popeyes', 'burger', r"popeyes", None),
 ('bchf', 'Big Fernand', 'BigFern.', 'burger', r"big fernand", ('FR',)),
 ('pita', 'Pitaya', 'Pitaya', 'burger', r"^pitaya\b", ('FR', 'BE', 'LU', 'CH')),
 ('poka', 'Pokawa', 'Pokawa', 'burger', r"^pokawa", ('FR',)),
 ('mezz', 'Mezzo di Pasta', 'Mezzo', 'burger', r"mezzo di pasta", ('FR',)),
 ('domi', "Domino's", 'Domino', 'burger', r"domino.?s", None),
 ('phut', 'Pizza Hut', 'PHut', 'burger', r"pizza hut", None),
 ('nyp', 'New York Pizza', 'NYPizza', 'burger', r"new york pizza", ('NL',)),
 ('piad', 'La Piadineria', 'Piadin.', 'burger', r"la piadineria", ('IT',)),
 ('alic', 'Alice Pizza', 'Alice', 'burger', r"^alice( pizza)?$", ('IT',)),
 ('spon', 'Pizzeria Spontini', 'Spontini', 'burger', r"\bspontini\b", ('IT',)),
 ('pokh', 'Poke House', 'PokeH.', 'burger', r"^poke house", None),
 ('ilpo', 'I Love Poke', 'ILovePoke', 'burger', r"^i love poke", ('IT',)),
 ('bill', 'Billy Tacos', 'BillyT.', 'burger', r"billy tacos", ('IT',)),
 ('sunb', 'Sunset Boulevard', 'Sunset', 'burger', r"sunset boulevard", ('DK',)),
 ('carl', "Carl's Jr.", "Carl's", 'burger', r"carl's jr", None),
 ('maxb', 'MAX Burgers', 'MAX', 'burger', r"^max( premium)? ?(burgers?|hamburgare)?$", ('DK', 'PL')),
 ('jagg', 'Jagger', 'Jagger', 'burger', r"^jagger\b", ('DK',)),
 ('bdok', 'Berlin Döner Kebap', 'BerlinD.', 'burger', r"^berlin d(ö|oe?)ner", ('PL',)),
 ('pasi', 'Pasibus', 'Pasibus', 'burger', r"pasibus", ('PL',)),
 ('nfis', 'North Fish', 'NorthF.', 'burger', r"north fish", ('PL',)),
 ('bobb', 'Bobby Burger', 'BobbyB.', 'burger', r"bobby burger", ('PL',)),
 ('sala', 'Salad Story', 'SaladS.', 'burger', r"salad story", ('PL',)),
 ('telp', 'Telepizza', 'Telep.', 'burger', r"telepizza", ('PL',)),
 ('dagr', 'Da Grasso', 'DaGrasso', 'burger', r"da grasso", ('PL',)),
 ('bagb', 'Bageterie Boulevard', 'Bageterie', 'burger', r"bageterie boulevard", ('CZ',)),
 ('sb', 'Starbucks', 'SB', 'kaffee', r"starbucks", None),
 ('mcc', 'McCafé', 'McCafé', 'kaffee', r"mc ?caf[eé]", None),
 ('dun', "Dunkin'", 'DUN', 'kaffee', r"dunkin", None),
 ('tchi', 'Tchibo', 'Tchibo', 'kaffee', r"tchibo", None),
 ('spet', 'Caffè Spettacolo', 'Spett.', 'kaffee', r"spettacolo", ('CH', 'LI')),
 ('ankr', 'Anker (Bäckerei)', 'Anker', 'kaffee', r"^anker\b|ankerbrot", ('AT',)),
 ('stro', 'Ströck', 'Ströck', 'kaffee', r"ströck", ('AT',)),
 ('aida', 'Aida', 'Aida', 'kaffee', r"^aida\b", ('AT',)),
 ('brez', 'Brezelkönig', 'Brezel', 'kaffee', r"brezelkönig", ('CH', 'LI')),
 ('pano', 'Panos', 'Panos', 'kaffee', r"^panos\b", ('BE', 'NL', 'LU')),
 ('exki', 'EXKi', 'EXKi', 'kaffee', r"\bexki\b", None),
 ('lpq', 'Le Pain Quotidien', 'LePain', 'kaffee', r"pain quotidien", None),
 ('bart', 'Bakker Bart', 'Bart', 'kaffee', r"bakker bart", ('NL',)),
 ('bbea', 'Bagels & Beans', 'Bagels', 'kaffee', r"bagels? ?(&|and|en) ?beans", ('NL',)),
 ('ahtg', 'AH to go', 'AH2go', 'kaffee', r"\bah to go\b|albert heijn to go", ('NL', 'BE')),
 ('migl', 'Migrolino', 'Migrol.', 'kaffee', r"migrolino", ('CH', 'LI')),
 ('cpro', 'Coop Pronto', 'Pronto', 'kaffee', r"coop pronto", ('CH', 'LI')),
 ('avec', 'avec', 'avec', 'kaffee', r"^avec\b", ('CH', 'LI')),
 ('billa', 'Billa stop & shop', 'BillaS', 'kaffee', r"billa (stop|now)", ('AT',)),
 ('paul', 'Paul', 'PAUL', 'kaffee', r"^(boulangerie )?paul$", ('FR', 'BE', 'LU', 'NL')),
 ('mblc', 'Marie Blachère', 'Blachère', 'kaffee', r"marie blach", None),
 ('ange', 'Boulangerie Ange', 'Ange', 'kaffee', r"^(boulangerie )?ange$", ('FR',)),
 ('loui', 'Boulangerie Louise', 'Louise', 'kaffee', r"^(boulangerie )?louise$", ('FR',)),
 ('feui', 'Feuillette', 'Feuill.', 'kaffee', r"feuillette", ('FR',)),
 ('bdor', 'Brioche Dorée', 'Brioche', 'kaffee', r"brioche dor", None),
 ('croi', 'La Croissanterie', 'Croiss.', 'kaffee', r"la croissanterie", ('FR',)),
 ('pdpa', 'Pomme de Pain', 'PommeP.', 'kaffee', r"pomme de pain", ('FR',)),
 ('fcof', 'French Coffee Shop', 'FrCoffee', 'kaffee', r"french coffee shop", ('FR',)),
 ('cali', 'La Mie Câline', 'MieCâl.', 'kaffee', r"mie c[aâ]line", ('FR',)),
 ('colu', 'Columbus Café', 'Columb.', 'kaffee', r"columbus caf", None),
 ('back', 'BackWerk', 'BackW', 'kaffee', r"back ?werk", None),
 ('joej', 'Joe & The Juice', 'Joe', 'kaffee', r"^joe ?(&|and) ?the juice", None),
 ('espr', 'Espresso House', 'EspressoH', 'kaffee', r"espresso house", None),
 ('lagk', 'Lagkagehuset', 'Lagkageh.', 'kaffee', r"lagkagehuset", ('DK',)),
 ('ckdk', 'Circle K', 'CircleK', 'kaffee', r"^circle k\b", ('DK', 'PL')),
 ('sevn', '7-Eleven', '7-Eleven', 'kaffee', r"^7[- ]?eleven", ('DK',)),
 ('zabk', 'Żabka', 'Żabka', 'kaffee', r"^[żz]abka", ('PL', 'CZ')),
 ('stpc', 'Stop Cafe (Orlen)', 'StopCafe', 'kaffee', r"^stop ?caf[eé]", ('PL', 'CZ')),
 ('cost', 'Costa Coffee', 'Costa', 'kaffee', r"^costa( coffee|$)", ('PL', 'CZ')),
 ('nero', 'Caffè Nero', 'Nero', 'kaffee', r"caff[eè] nero", ('PL',)),
 ('sowa', 'Cukiernia Sowa', 'Sowa', 'kaffee', r"cukiernia sowa|^sowa$", ('PL',)),
 ('gryc', 'Grycan', 'Grycan', 'kaffee', r"^grycan", ('PL',)),
 ('cros', 'CrossCafe', 'CrossC.', 'kaffee', r"cross ?caf[eé]", ('CZ',)),
 ('pane', 'Paneria', 'Paneria', 'kaffee', r"^paneria", ('CZ',)),
 ('chef', 'Chef Express', 'ChefExp.', 'kaffee', r"chef ?express", ('IT',)),
 ('venc', 'Venchi', 'Venchi', 'kaffee', r"^venchi", ('IT',)),
 ('grom', 'Grom', 'Grom', 'kaffee', r"^grom$", ('IT',)),
 ('12oz', '12oz Coffee Joint', '12oz', 'kaffee', r"^12 ?oz", ('IT',)),
 ('valk', 'Van der Valk', 'Valk', 'rast', r"van der valk", None),
 ('lapl', 'La Place', 'LaPlace', 'rast', r"^la place\b", ('NL', 'BE')),
 ('lunc', 'Lunch Garden', 'LunchG', 'rast', r"lunch ?garden", ('BE',)),
 ('buff', 'Buffalo Grill', 'Buffalo', 'rast', r"buffalo grill", None),
 ('flun', 'Flunch', 'Flunch', 'rast', r"\bflunch\b", ('FR',)),
 ('camp', 'Campanile', 'Campan.', 'rast', r"^campanile\b", ('FR', 'BE', 'NL', 'LU')),
 ('cour', 'Courtepaille', 'Courtep.', 'rast', r"courtepaille", ('FR',)),
 ('hipp', 'Hippopotamus', 'Hippo', 'rast', r"hippopotamus", ('FR',)),
 ('leon', 'Léon (Fischrestaurant)', 'Léon', 'rast', r"^l[eé]on( de bruxelles|$| -|,)", ('FR',)),
 ('bouc', 'La Boucherie', 'Bouch.', 'rast', r"^(restaurant )?la boucherie$", ('FR',)),
 ('dela', 'Del Arte', 'DelArte', 'rast', r"del arte", ('FR',)),
 ('memp', 'Memphis', 'Memphis', 'rast', r"^memphis( coffee)?$", ('FR',)),
 ('auba', 'Au Bureau', 'AuBur.', 'rast', r"^au bureau\b", ('FR',)),
 ('cres', 'Crescendo', 'Cresc.', 'rast', r"^crescendo\b", ('FR',)),
 ('bire', 'Bistro Régent', 'Régent', 'rast', r"bistrot? (le )?r[eé]gent", ('FR',)),
 ('poiv', 'Poivre Rouge', 'PoivreR', 'rast', r"poivre rouge", ('FR',)),
 ('truf', 'La Pataterie', 'Patat.', 'rast', r"la pataterie", ('FR',)),
 ('pfou', '3 Brasseurs', '3Brass.', 'rast', r"(^| )(3|trois) brasseurs", ('FR',)),
 ('land', 'Landzeit', 'Landz.', 'rast', r"landzeit", ('AT',)),
 ('rosb', 'Rosenberger', 'Rosenb.', 'rast', r"rosenberger", ('AT',)),
 ('oldt', 'Oldtimer', 'Oldt.', 'rast', r"^oldtimer|rast.*oldtimer", ('AT',)),
 ('auto', 'Autogrill', 'Autogr.', 'rast', r"autogrill", None),
 ('mrch', 'Marché', 'Marché', 'rast', r"^marché\b", ('AT', 'CH', 'LI', 'DE')),
 ('ispr', 'Interspar-Restaurant', 'Interspar', 'rast', r"interspar", ('AT',)),
 ('xxxl', 'XXXLutz-Restaurant', 'XXXL', 'rast', r"xxxl", ('AT', 'DE', 'CH')),
 ('migr', 'Migros-Restaurant', 'Migros', 'rast', r"migros|\bmr?m\b restaurant", ('CH', 'LI')),
 ('coop', 'Coop-Restaurant', 'Coop', 'rast', r"^coop\b", ('CH', 'LI')),
 ('mano', 'Manora', 'Manora', 'rast', r"manora", ('CH', 'LI')),
 ('spig', 'SPIGA', 'SPIGA', 'rast', r"^spiga\b", ('CH', 'LI')),
 ('oldw', 'Old Wild West', 'OldWild', 'rast', r"old wild west", None),
 ('road', 'Roadhouse', 'Roadh.', 'rast', r"roadhouse", ('IT',)),
 ('sarn', 'Sarni', 'Sarni', 'rast', r"^sarni\b", ('IT',)),
 ('ross', 'Rossopomodoro', 'RossoP.', 'rast', r"rosso ?pomodoro", ('IT',)),
 ('sign', 'Signorvino', 'Signorv.', 'rast', r"signorvino", ('IT',)),
 ('disp', 'Dispensa Emilia', 'Dispensa', 'rast', r"dispensa emilia", ('IT',)),
 ('dopp', 'Doppio Malto', 'DoppioM.', 'rast', r"doppio malto", ('IT',)),
 ('wien', 'Wiener Haus', 'WienerH.', 'rast', r"wiener ?haus", ('IT',)),
 ('lowe', 'Löwengrube', 'Löweng.', 'rast', r"l[oö]wengrube", ('IT',)),
 ('amgr', 'America Graffiti', 'AmGraff.', 'rast', r"america graffiti", ('IT',)),
 ('eata', 'Eataly', 'Eataly', 'rast', r"^eataly", ('IT',)),
 ('waga', 'Wagamama', 'Wagam.', 'rast', r"wagamama", ('IT',)),
 ('sush', 'Sushiko', 'Sushiko', 'rast', r"^sushiko", ('IT',)),
 ('bone', "Bone's", 'Bones', 'rast', r"^bone'?s\b", ('DK',)),
 ('jens', 'Jensens Bøfhus', 'Jensens', 'rast', r"jensen'?s b", ('DK',)),
 ('hali', 'Halifax', 'Halifax', 'rast', r"^halifax", ('DK',)),
 ('flam', 'Restaurant Flammen', 'Flammen', 'rast', r"\bflammen\b", ('DK',)),
 ('sphi', 'Sphinx', 'Sphinx', 'rast', r"^sphinx", ('PL',)),
 ('husa', 'Potrefená husa', 'Husa', 'rast', r"potrefen[aá] husa", ('CZ',)),
 ('kolk', 'Kolkovna', 'Kolkovna', 'rast', r"kolkovna", ('CZ',)),
 ('ikea', 'IKEA', 'IKEA', 'rast', r"\bikea\b", None),
 ('losi', "L'Osteria", "L'Ost.", 'rast', r"^l.osteria\b", None),
 ('vapi', 'Vapiano', 'Vapiano', 'rast', r"vapiano", None),
 ('csol', 'Cafe Del Sol', 'DelSol', 'rast', r"cafe ?& ?bar celona|caf[eé] del sol", None),
 ('ff', 'Andere Imbisse', 'Imbiss', 'burger', None, None),
 ('cafe', 'Café', 'Café', 'kaffee', None, None),
 ('bak', 'Bäckerei', 'Bäck.', 'kaffee', None, None),
 ('rest', 'Restaurant', 'Rest.', 'rast', None, None),
 ('lounge', 'Tesla Lounge', 'Lounge', 'sonst', None, None),
 ('wc', 'Toiletten (öffentl.)', 'WC', 'sonst', None, None),
 ('sm', 'Supermarkt', 'Markt', 'sonst', None, None),
 ('conv', 'Kiosk / Shop', 'Shop', 'sonst', None, None),
 ('hotel', 'Hotel', 'Hotel', 'sonst', None, None),
 ('fuel', 'Tankstelle', 'Tanke', 'sonst', None, None),
 ('mall', 'Einkaufszentrum', 'Mall', 'sonst', None, None),
 ('play', 'Spielplatz', 'Spielpl.', 'sonst', None, None)]
CHAINS = [(c[0], re.compile(c[4]), c[5]) for c in CH if c[4]]
GRP = {c[0]: c[3] for c in CH}
MIN = 2  # Ketten mit weniger Standorten zählen nur zur Kategorie
FOODISH = ('fast_food', 'restaurant', 'cafe', 'ice_cream')

def hav(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c); dp, dl = p2 - p1, math.radians(d - b)
    x = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*6371000*math.asin(math.sqrt(x))

def classify(t, land):
    """-> (Kette oder None, Kategorie oder None)"""
    am, sh, tou = t.get('amenity'), t.get('shop'), t.get('tourism')
    names = [re.sub('[’´`]', "'", t.get(k, '')).strip().lower() for k in ('brand', 'name')]
    if any('tesla' in n for n in names) and (am == 'lounge' or any('lounge' in n for n in names)): return None, 'lounge'
    cat = ({'fast_food': 'ff', 'restaurant': 'rest', 'cafe': 'cafe', 'ice_cream': 'cafe', 'toilets': 'wc', 'fuel': 'fuel'}.get(am)
        or {'supermarket': 'sm', 'bakery': 'bak', 'pastry': 'bak', 'convenience': 'conv', 'mall': 'mall', 'department_store': 'mall'}.get(sh)
        or ('hotel' if tou in ('hotel', 'motel') else 'play' if t.get('leisure') == 'playground' else None))
    # Friture gilt auch ohne passenden Namen
    if land in ('BE', 'NL', 'LU', 'FR') and am == 'fast_food' and re.search('fri(tu|e)|french_fries', t.get('cuisine', '')) and not any(rx.search(n) for k, rx, _ in CHAINS if k != 'frit' for n in names): return 'frit', cat
    food = am in FOODISH or sh in ('bakery', 'pastry')
    for k, rx, l in CHAINS:
        if l and land not in l: continue
        if not any(n and rx.search(n) for n in names): continue
        if food or (k in ('migl', 'cpro', 'avec', 'billa', 'ahtg', 'zabk', 'ckdk', 'sevn', 'stpc') and sh in ('convenience', 'supermarket')) or (k in ('valk', 'camp') and cat == 'hotel'):
            return k, cat
    return None, cat

def main():
    sites = lies('standorte.json')
    fehlt = [s['name'] for s in sites if not os.path.exists(pfad(f'umgebung/{s["id"]}.json'))]
    if fehlt: raise SystemExit(f'Für {len(fehlt)} Charger fehlt die Umgebung ({", ".join(fehlt[:3])} …). Zuerst umgebung.py starten.')
    PR = lies('preise.json') if alter_tage('preise.json') < float('inf') else {}  # Schlüssel = Charger-ID
    out, orte = [], set()
    for s in sites:
        la, lo, land = s['gps']['latitude'], s['gps']['longitude'], s['land']
        near = []
        for el in lies(f'umgebung/{s["id"]}.json'):
            t, c = el.get('tags', {}), el.get('center', el)
            pla, plo = c['lat'], c['lon']
            orte.add((el['type'], el['id']))
            d = round(hav(la, lo, pla, plo))
            if d <= 500:
                ch, cat = classify(t, land)
                if ch or cat: near.append((d, ch, cat, t.get('name') or t.get('brand') or ''))
        near.sort(key=lambda x: x[0])
        fac = s.get('facilityName') or ''
        fk = next((k for k, rx, l in CHAINS if (not l or land in l) and rx.search(fac.lower())), None)
        out.append((s, near, fac, fk))
    use = Counter(k for s, near, fac, fk in out for k in {x[1] for x in near} | {fk} if k)
    land_of = {k: l for k, _, l in CHAINS}
    keep = {k for k, n in use.items() if n >= (5 if land_of[k] == ('FR',) else MIN)}  # rein französische Ketten erst ab 5
    res = []
    for s, near, fac, fk in out:
        a, pl, seen = {}, [], set()
        for d, ch, cat, nm in near:
            ch = ch if ch in keep else None
            ks = [ch] if ch else []
            # Ketten zählen auch zur Kategorie; reine Imbissketten nicht zu „Andere Imbisse“
            if cat and not (ch and cat == 'ff'): ks.append(cat)
            if ch in ('valk', 'camp'): ks.append('rest')
            for k in ks: a.setdefault(k, d)
            key = (ks[0], nm)
            if key not in seen: seen.add(key); pl.append([ks[0], nm, d])
        # Essen zuerst sichern, dann mit Nächstem auffüllen
        food = [x for x in pl if GRP[x[0]] != 'sonst'][:14]; rest = [x for x in pl if GRP[x[0]] == 'sonst'][:8]
        pl = sorted(food + rest, key=lambda x: x[2])
        if 'tesla lounge' in fac.lower(): a['lounge'] = 0
        if fk in keep:
            a[fk] = min(a.get(fk, 0), 0)
            if fk == 'valk': a['rest'] = 0
        st, ad = s.get('stalls') or {}, s['address']
        name = re.sub(r',\s*(Germany|Austria|Switzerland|Liechtenstein|Belgium|Netherlands|Luxembourg|France|Italy|Poland|Czech Republic|Czechia|Denmark)\b', '', s['name'])
        res.append({'id': s['id'], 'l': s['land'], 'n': name, 'city': ad.get('city') or '', 'street': ad.get('street') or '', 'zip': ad.get('zip') or '', 'state': ad.get('state') or '',
            'la': round(s['gps']['latitude'], 6), 'lo': round(s['gps']['longitude'], 6), 'st': s.get('stallCount') or 0, 'kw': s.get('powerKilowatt') or 0,
            'v4': st.get('v4', 0), 'v3': st.get('v3', 0), 'v2': st.get('v2', 0), 'acc': st.get('accessible', 0), 'trl': st.get('trailerFriendly', 0),
            'sol': bool(s.get('solarCanopy')), 'oth': bool(s.get('otherEVs')), 'h': s.get('hours') or s.get('facilityHours') or '',
            'f': fac, 'o': s.get('dateOpened') or '', 'ps': s.get('plugshareId'), 'exp': s['status'] == 'EXPANDING', 'a': a, 'p': pl, **({'pr': PR[str(s['id'])]['p'], 'prs': PR[str(s['id'])]['s']} if str(s['id']) in PR else {})})
    AM = [list(c[:4]) for c in CH if c[4] is None or c[0] in keep]
    schreib('charger.json', {'charger': res, 'ketten': AM})
    by = defaultdict(Counter)
    for c in res:
        for k in c['a']: by[k][c['l']] += 1
    print(len(res), 'Charger', dict(Counter(c['l'] for c in res)), len(orte), 'Orte,', sum('pr' in c for c in res), 'Preise')
    for a_ in AM: print(f'{a_[1]:24}', dict(by[a_[0]]))
    print('zu selten für einen eigenen Eintrag:', {k: n for k, n in use.items() if k not in keep}, '| nirgends gefunden:', [k for k, *_ in CHAINS if k not in use])


if __name__ == '__main__':  # netze_umgebung.py nutzt CH, CHAINS, GRP und classify mit
    main()
