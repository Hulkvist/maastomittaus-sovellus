"""Helsingin karttareunasta aloitettu seinähaku. Kaikki palautetut sijainnit ovat pilven työkehyksessä."""
import numpy as np

# Oletustilan (aukot suljetaan) rajat. Testit muuttavat näitä mutaatioina.
CHAIN_GAP = .5        # saman suoran ketjun osien suurin väli, m
CHAIN_LENGTH = 5.     # tätä pidempi ketju säilyy kokonaan, m
OPENING_WIDTH = 5.    # suljettavan aukon suurin leveys, m
RESTORE_DEPTH = .35   # karttasovite (mapSeed) palautetaan vain näin lähellä kartan sivua, m
DENSE_SHARE = .5     # syvän karttasovitteen palautus: osuus kohteen viivojen mediaanitiheydestä
COVER_SHARE = .8      # piilotettu viiva on katettu, kun näkyvä viiva on vähintään tämän osuuden edessä
COVER_BAND = .6       # kattavan viivan kaista: piilotetusta viivasta enintään kartan sivu + tämä, m
RECESS_DEPTH = 1.5    # syvennyksen takaseinän suurin syvyys aukon takana (eri syvyisten osien silta), m
DOUBLE_BAND = 1.05    # kaksoisviiva: etuviiva enintään tämän päässä, m
SEED_OFFSET = .5      # lyhyen kartan sivun suoja ei koske karttasovitetta tätä kauempana sivusta, m
CONTINUE_ANGLE = 8.    # piilotettu viiva jatkaa julkisivua: suuntaero enintään, astetta
CONTINUE_OFFSET = .25  # ja päät enintään näin kaukana julkisivuviivan suorasta, m
CONTINUE_GAP = 1.     # ja väli julkisivuviivan päähän enintään, m
DOUBLE_SHARE = .5     # päätelty kaksoisviiva: mitattua julkisivua edessä vähintään tämä osuus pituudesta
FACADE_UPPER = 3.     # yläjulkisivun pisteet: korkeus maasta vähintään, m
FACADE_SHARE = .6     # silta kartan sivulle: yläjulkisivua vähintään tällä osuudella sillan pituudesta
FACADE_SIDE = 6.      # silta kartan sivulle vain vähintään näin pitkälle ulkosivulle (ei erkkerin sivua), m
FACADE_DEPTH = .38    # silta kartan sivulle vain, kun piilotettu viiva on vähintään näin syvällä (näyteikkunat ja julkisivun portaat 0,2-0,35 m), m
BRIDGE_REACH = 1.5    # sillan pää liitetään enintään näin kaukana olevaan julkisivuviivan päähän, m
JAMB_BAND = .15       # sillan maantason pieli (pilari, oven tai portin pieli, viereinen julkisivu): sillan suorasta enintään, m
JAMB_LOW = 1.         # pielen pisteet korkeusväliltä JAMB_LOW-JAMB_HIGH (kaide, porras ja penkki ovat alempana), m
JAMB_HIGH = 2.2
JAMB_TOP = 2.6        # läpinäkymä pielen kohdalla tarkistetaan JAMB_LOW-JAMB_TOP: pieli jatkuu kohti yläjulkisivua, aita
                      # tai ihminen ei (erkkerin tai ulokkeen pohja on 2,3 m:stä ylöspäin), m
JAMB_DEEP = 2.        # läpinäkymä: pisteitä sillan tason takana 2 * JAMB_BAND-JAMB_DEEP, m
JAMB_CELL = .2        # pielen sarakkeen leveys sillan suunnassa (sarakkeet JAMB_CELL / 2 välein), m
JAMB_POINTS = 2       # sarakkeen näyttö (pieli tai läpinäkymä): vähintään näin monta pistettä
JAMB_SEE = .25        # pieli: läpinäkymän pisteitä enintään tämä osuus sarakkeen tason pisteistä (pisteiden suhde ei
                      # riipu pistetiheydestä eikä maanpinnan korkeusvirheestä)
JAMB_OPEN = .75       # ei pieltä: läpinäkymä vähintään tällä osuudella sillan pään ulkopuolisista sarakkeista
PLANE_SIDE = 6.       # yksi taso julkisivua kohti: vain vähintään näin pitkät kartan ulkosivut, m
PLANE_BAND = 1.2      # julkisivun tason viivat: kartan sivun suuntaiset, enintään näin kaukana sivusta, m
PLANE_GAP = .25       # eri tasot: tasojen offsetero vähintään, m
PLANE_TOL = .1        # tason pinta: pisteet enintään näin kaukana tasosta, m
PLANE_RATIO = 1.5     # pisteet valitsevat tason, kun sen täyttö on vähintään tämä kerroin toisen tason täytöstä
PLANE_KEEP = 5.       # toisen tason viiva säilyy (oikea porrastus), kun se on vähintään näin pitkä ja ...
PLANE_STRONG = .5     # ... sen oma täyttö on vähintään tämä osuus valitun tason täytöstä samalla matkalla
PLANE_LOW = 3.        # maantaso: 0,3 m - tämä korkeus, m
PLANE_JOIN = 1.       # valitun tason silta jatkuu piilotettujen viivojen välisen enintään näin pitkän raon yli, m
STRAY_LENGTH = 3.     # irrallinen sisäpätkä: enintään näin pitkä, m
STRAY_DEPTH = .2      # ja kokonaan vähintään näin syvällä kartan ulkosivujen sisäpuolella (kartan sivulla oleva pala on
                      # julkisivua, vaikka sen edessä olisi toinen viiva), m
STRAY_FREE = .25      # pää on vapaa, kun muuta näkyvää viivaa ei ole näin lähellä, m; pätkä vähintään 2 * STRAY_FREE
CROSS_ANGLE = 20.     # risteys: lähes samansuuntaiset viivat (saman seinän palat), astetta
CROSS_TRIM = .6       # risteyksen yli menevä pää katkaistaan, kun se on enintään näin pitkä, m
CROSS_LINK = .05      # viivan pää on liitetty toiseen viivaan, kun niiden päät ovat näin lähellä: sitä ei katkaista, m
DECISIONS = None      # vianetsintä: lista, johon keep_uncovered kirjaa päätöksensä
PLANE_LOG = None      # vianetsintä: lista, johon one_plane kirjaa kunkin sivun tasot


def crop_runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return zip(edges[::2], edges[1::2])


def horizontal_rails(along, heights):
    """Tunnista muutama ohut vaakajuova, joiden välit ovat tyhjät seinän matkalla."""
    span = np.ptp(along)
    if span < .75:
        return False
    count = max(2, int(np.ceil(span / .8)))
    columns = np.minimum(count - 1, ((along - along.min()) * count / span).astype(int))
    # Arvioi yhteinen kaltevuus jaksojen korkeuskvantiileista. Usean eri kvantiilin
    # pitää kallistua samaan suuntaan, jotta epätasainen seinäotos ei näytä kaiteelta.
    if count >= 4:
        centers, profiles = [], []
        order = np.argsort(columns)
        for rows in np.split(order, np.flatnonzero(np.diff(columns[order])) + 1):
            values = heights[rows]
            if len(values) >= 8:
                centers.append(np.median(along[rows]))
                profiles.append(np.quantile(values, [.1, .5, .9], method="nearest"))
        if len(centers) >= 4:
            direction = np.asarray(centers) - np.mean(centers)
            slopes = direction @ np.asarray(profiles) / (direction @ direction)
            if np.ptp(slopes) * span < .15:
                slope = np.median(slopes)
                if .04 < abs(slope) * span and abs(slope) <= .2:
                    heights = heights - slope * (along - along.min())
    # Solun koko on 6 cm, joten kapea tanko voi täyttää usean solun.
    levels = np.floor((heights - heights.min()) / .06).astype(int)
    occupied = np.zeros((count, levels.max() + 1), dtype=bool)
    occupied[columns, levels] = True
    widespread = occupied.sum(axis=0) >= max(2, int(np.ceil(.55 * count)))
    stripes = list(crop_runs(widespread))
    if len(stripes) < 2 or any(stop - start > 3 for start, stop in stripes):
        return False
    if any(next_start - stop < 3 for (_, stop), (next_start, _) in zip(stripes, stripes[1:])):
        return False
    # Myös samassa tasossa olevat pystytolpat sallitaan kaiteen näytössä.
    return np.mean(widespread[levels]) >= .9


def fit_edge(sp, xyz, heights, index, a, b, opt):
    delta = b - a
    length = np.linalg.norm(delta)
    if length < .75:
        return []
    axis = delta / length
    normal = np.array([-axis[1], axis[0]])
    ids = index.box(np.minimum(a, b)-1.2, np.maximum(a, b)+1.2)
    xy = xyz[ids, :2]
    t = (xy-a) @ axis
    side = (xy-a) @ normal
    near = (t >= -.25) & (t <= length+.25) & (abs(side) <= 1.)
    t, side, xy, h = t[near], side[near], xy[near], heights[ids][near]
    if len(t) < 16:
        return []
    # Peräkkäisillä puolen metrin osuuksilla etsitään sivusuunnan huippu.
    # Yksi vaakasuora parvekelaatta voi täyttää vain yhden tai kaksi korkeuskerrosta.
    along = np.floor((t+.25)/.5).astype(int)
    lateral = np.minimum(39, np.floor((side+1.)/.05).astype(int))
    level = np.floor(h/.4).astype(int)
    n = int(np.ceil((length+.5)/.5))+1
    occupied = np.zeros((n, 40, 15), bool)
    occupied[along, lateral, level] = True
    bands = occupied.copy()
    bands[:, 1:] |= occupied[:, :-1]
    bands[:, :-1] |= occupied[:, 1:]
    lower = bands[:, :, :6].sum(axis=2)
    support = bands.sum(axis=2)
    supported = (lower >= 2) & (support >= 4)
    # Valitse pituudeltaan jatkuva pinta. Yksittäisen tiheän ikkunan tai puun pistemäärä ei ratkaise.
    continuity = np.pad(supported, ((2, 2), (0, 0))).astype(float)
    votes = sum(continuity[i:i+n] for i in range(5))
    score = np.where(supported, votes + .12*lower + .04*support - .15*np.abs(np.arange(40)-19.5)/20, -1.)
    pos = np.argmax(score, axis=1)
    valid = score[np.arange(n), pos] >= 0
    offset = -.975 + .05*pos
    # Säilytä vain havaitut jatkuvat palat. Älä vedä julkisivua porttikäytävän aukon yli.
    result = []
    for lo, hi in crop_runs(valid):
        breaks = np.r_[lo, lo+1+np.flatnonzero(abs(np.diff(offset[lo:hi])) > .20), hi]
        for i, j in zip(breaks[:-1], breaks[1:]):
            if j-i < 2:
                continue
            keep = (along >= i) & (along < j) & (abs(side-offset[along]) <= .095)
            pts = xy[keep]
            if len(pts) < 12:
                continue
            # Sovita sama pintasuunta myös erillisissä korkeusleikkauksissa.
            # Vähintään kahden leikkauksen täytyy osua samaan linjaan pätkän keskellä.
            layers = np.floor(h[keep] / .8).astype(int)
            midpoint = np.median(pts, axis=0)
            fits = []
            for layer in np.unique(layers):
                slice_points = pts[layers == layer]
                if len(slice_points) < 6 or np.ptp((slice_points-a) @ axis) < .6:
                    continue
                # Tasavälinen osajoukko rajaa SVD:n kustannuksen tiheässä keilauksessa.
                d, off = sp._fit_line(slice_points[::max(1, len(slice_points)//256)])
                if abs(d @ axis) >= np.cos(np.radians(12)):
                    normal_fit = np.array([-d[1], d[0]])
                    shift = (off - midpoint @ normal_fit) / (normal @ normal_fit)
                    fits.append((layer, shift))
            if len(fits) < 2:
                continue
            center = np.median([shift for _, shift in fits])
            agreeing = [layer for layer, shift in fits if abs(shift-center) <= .07]
            if len(agreeing) < 2:
                continue
            agreeing_points = np.isin(layers, agreeing)
            if horizontal_rails(t[keep][agreeing_points], h[keep][agreeing_points]):
                continue
            pts = pts[agreeing_points]
            # Yksi ääni kullakin sijainnilla. Sovita suunta pilveen myös vinolla karttaviivalla.
            cells = np.floor(pts/.03).astype(np.int64)
            _, which = np.unique(cells, axis=0, return_index=True)
            pts = pts[which]
            d, off = sp._fit_line(pts)
            if abs(d @ axis) < np.cos(np.radians(12)):
                continue
            norm = np.array([-d[1], d[0]])
            pts = pts[abs(pts @ norm-off) <= .06]
            if len(pts) < 8:
                continue
            along_fit = pts @ d
            ends = np.quantile(along_fit, [.01, .99])
            if ends[1] - ends[0] < max(.75, opt.min_length if opt is not None else 0.):
                continue
            p, q = ends[:, None]*d + norm*off
            result.append(sp.Segment(p, q, d, off, pts, snapped=True))
    return result


def neighbours(seg, edges):
    """Samansuuntaisien karttareunojen tuki pitkin janaa. Mittakaava on metrejä."""
    xy = seg.p0 + np.linspace(0, 1, max(3, int(np.ceil(seg.length/.5))+1))[:, None]*(seg.p1-seg.p0)
    supported = np.zeros(len(xy), bool)
    for a, d, length in edges:
        if abs(d @ seg.direction) < np.cos(np.radians(12)):
            continue
        delta = xy-a
        t = delta @ d
        supported |= (t >= -.4) & (t <= length+.4) & (abs(delta[:, 0]*d[1]-delta[:, 1]*d[0]) <= 1.)
    return supported.mean()


def corner_evidence(pts, heights, index, end, outward, corner, length):
    """Seuraa kummankin seinän pintaa erikseen seinän sisältä kohti leikkausta."""
    start = end - min(.65, .45*length)*outward
    reach = (corner-start) @ outward
    if reach < .2:
        return None
    ids = index.box(np.minimum(start, corner)-.14, np.maximum(start, corner)+.14)
    delta = pts[ids, :2]-start
    t = delta @ outward
    lateral = delta @ np.array([-outward[1], outward[0]])
    near = (t >= 0) & (t <= reach) & (np.abs(lateral) <= .095)
    if not near.any():
        return None
    # Viimeinen ruutu loppuu kulmaan. Yksittäinen poikittainen pinta tai vaakalaatta ei riitä.
    n = max(1, int(np.ceil(reach/.24)))
    cells = np.minimum(n-1, (t[near]*n/reach).astype(int))
    layers = (heights[ids][near]/.4).astype(int)
    votes = np.zeros((n,15), bool)
    votes[cells,layers] = True
    if np.any(votes.sum(axis=1) < 3) or np.any(~votes[:,:7].any(axis=1)):
        return None
    continuous = votes.sum(axis=0) >= max(1, int(np.ceil(.70*n)))
    return continuous, pts[ids[near],:2]


def join_corners(segments, pts, heights, index, min_length=0.):
    """Sovita kahden vapaan, pisteiden tukeman seinän päät niiden suorien leikkaukseen."""
    if index is None:
        return
    ends, directions, members, lengths = [], [], [], []
    for s in segments:
        if s.length < .70 or "kaari" in s.info or s.info.get("silta") or len(s.points) == 0:
            continue
        direction = (s.p1-s.p0)/s.length
        for end, outward, slot in [(s.p0,-direction,0), (s.p1,direction,1)]:
            ends.append(end.copy())
            directions.append(outward)
            members.append((s,slot))
            lengths.append(s.length)
    if len(ends) < 2:
        return
    ends, directions = np.array(ends), np.array(directions)
    fixed = set()
    proposals = []
    for i, (a,u) in enumerate(zip(ends,directions)):
        delta = ends[i+1:]-a
        around = (delta*delta).sum(axis=1) <= 2.8**2
        angled = np.abs(directions[i+1:] @ u) < np.cos(np.deg2rad(30))
        for j in i+1+np.flatnonzero(around & angled):
            b,v = ends[j],directions[j]
            if np.linalg.norm(a-b) <= .30:
                fixed.update((i,j))
                continue
            det = u[0]*v[1]-u[1]*v[0]
            w = b-a
            t = (w[0]*v[1]-w[1]*v[0])/det
            h = (w[0]*u[1]-w[1]*u[0])/det
            if not (-.12 <= t <= min(1.35,.5*lengths[i]) and -.12 <= h <= min(1.35,.5*lengths[j])):
                continue
            proposals.append((abs(t)+abs(h),i,j,a+t*u))
    for _,i,j,corner in sorted(proposals,key=lambda pair: pair[:3]):
        if i in fixed or j in fixed:
            continue
        # Vastakkainen pää on voinut jo siirtyä saman kulma-ajon aikana.
        if any(np.linalg.norm(corner - (seg.p1 if slot == 0 else seg.p0)) < min_length
               for seg, slot in (members[i], members[j])):
            continue
        evidence = [corner_evidence(pts, heights, index, ends[k], directions[k], corner, lengths[k]) for k in (i,j)]
        if any(e is None for e in evidence) or np.count_nonzero(evidence[0][0] & evidence[1][0]) < 2:
            continue
        fixed.update((i,j))
        for k, (_, measured) in zip((i,j), evidence):
            seg, slot = members[k]
            if slot == 0:
                seg.p0 = corner.copy()
            else:
                seg.p1 = corner.copy()
            seg.points = np.vstack([seg.points, measured])
            seg.info.setdefault("joinedEnds", []).append(slot)


def surface_columns(a, b, xyz, heights, index, width=.075, step=.28):
    """Aukko ja seinä erotetaan pisteistä erikseen jokaisen pituusruudun kohdalla."""
    length = np.linalg.norm(b-a)
    axis = (b-a)/length
    ids = index.box(np.minimum(a, b)-width, np.maximum(a, b)+width)
    delta = xyz[ids, :2]-a
    t = delta @ axis
    near = (t >= 0) & (t <= length) & (abs(delta @ [-axis[1], axis[0]]) <= width)
    count = max(1, int(np.ceil(length/step)))
    cells = np.minimum(count-1, (t[near]*count/length).astype(int))
    layers = np.zeros((count, 15), bool)
    layers[cells, (heights[ids[near]]/.4).astype(int)] = True
    return layers, ids[near]


def inside_one_ring(points, rings):
    # Sisäpihaa kiertävän reiän sisällä päällekkäisiä renkaita on kaksi.
    depth = np.zeros(len(points), int)
    bounds_lo, bounds_hi = points.min(0), points.max(0)
    for vertices, low, high in rings:
        if np.any(bounds_hi < low) or np.any(bounds_lo > high):
            continue
        a, b = vertices, np.roll(vertices, -1, axis=0)
        cross = a[:, 1] != b[:, 1]
        a, b = a[cross], b[cross]
        y = points[:, 1, None]
        cuts = (a[:, 1] > y) != (b[:, 1] > y)
        x = a[:, 0]+(y-a[:, 1])*(b[:, 0]-a[:, 0])/(b[:, 1]-a[:, 1])
        depth += np.count_nonzero(cuts & (points[:, 0, None] < x), axis=1) % 2
    return np.all(depth == 1)


def interior_fragments(segments, ends, lengths, axes, local, locked, rings, pts, heights, index):
    # Näytön pitää olla heikko sisäviivalla JA vahva etummaisella julkisivulla.
    # Karttareunan etäisyys ei yksin oikeuta poistoon edes syvällä rakennuksessa.
    ring_boxes = [(r, r.min(0), r.max(0)) for r in rings]
    hidden = set()
    for i in np.flatnonzero(local & (lengths >= 1.5) & (lengths <= 5.)):
        if not segments[i].info.get("silta") or not inside_one_ring(ends[i].mean(0)[None,:], ring_boxes):
            continue
        # Sokkelitasolla aukko, sen päällä palkki ja taaempana matala pinta.
        # Tutki vapaa väli ilman pielten pisteitä. Pieliseinät jäävät ennalleen.
        u = axes[i]
        n = np.array([-u[1],u[0]])
        middle = ends[i,0] + np.array([.30,.50,.70])[:,None]*(ends[i,1]-ends[i,0])
        if not inside_one_ring(np.vstack([middle-.32*n, middle+.32*n]), ring_boxes):
            continue
        a, b = ends[i,0]+.30*u, ends[i,1]-.30*u
        face, _ = surface_columns(a,b,pts,heights,index)
        if face[:,:6].any(1).mean() > .2 or (face[:,7:].sum(1) >= 2).mean() < .75:
            continue
        for shift in np.r_[np.arange(-2.,-.24,.1), np.arange(.25,2.01,.1)]:
            back, _ = surface_columns(a+shift*n, b+shift*n, pts, heights, index)
            if (back[:,:6].sum(1) >= 2).mean() >= .65:
                hidden.add(i)
                break
    for i in np.flatnonzero(local & (lengths <= 5.) & ~locked.any(axis=1)):
        a, b = ends[i]
        if lengths[i] < .01 or not inside_one_ring(np.array([a, (a+b)/2, b]), ring_boxes):
            continue
        inner, rows = surface_columns(a, b, pts, heights, index)
        # Ikkunan tausta jää usein yhteen korkeuskaistaan. Myös vain
        # vaakalaattojen tasoilla osuva poikkiviiva voi näyttää karttaseinältä.
        low_only = (inner[:, 7:].any(1).mean() < .20)
        thin = (inner.sum(1) >= 4).mean() <= .25
        door = (len(rows) and np.quantile(heights[rows], .05) < .65
                and (inner[:,2:6].sum(1) >= 3).mean() >= .5)
        if door or not (low_only or thin):
            continue
        # Hae ulompi pinta KARTAN läheltä pisteistä: ikkunan kohdalla voi
        # puuttua juuri ulompi laskentajana. Tarkista myös kummatkin olkapäät.
        for vertices, lo, hi in ring_boxes:
            if np.any(ends[i].max(0)+2 < lo) or np.any(ends[i].min(0)-2 > hi):
                continue
            for start, stop in zip(vertices, np.roll(vertices,-1,axis=0)):
                edge = stop-start
                length = np.linalg.norm(edge)
                if length < lengths[i]:
                    continue
                axis = edge/length
                if abs(axis @ axes[i]) < np.cos(np.radians(12)):
                    continue
                normal = np.array([-axis[1],axis[0]])
                along = (ends[i]-start) @ axis
                side = (ends[i]-start) @ normal
                if along.min() < -.1 or along.max() > length+.1 or not (.30 <= abs(side.mean()) <= 1.8):
                    continue
                if np.min(side * np.sign(side.mean())) < .20:
                    continue
                outside = start + along[:,None]*axis - .12*np.sign(side.mean())*normal
                if inside_one_ring(outside, ring_boxes):
                    continue
                for shift in (0., -.10, .10, -.20, .20, -.30, .30):
                    if np.min(abs(side-shift)) < .20:
                        continue
                    edge_a = start + (along.min()-.35)*axis + shift*normal
                    edge_b = start + (along.max()+.35)*axis + shift*normal
                    outer, _ = surface_columns(edge_a, edge_b, pts, heights, index, width=.085)
                    # Ulkoseinän on jatkuttava korkealla ja matalalla myös
                    # pätkän päiden ohi. Pelkkä yläpuolinen palkki ei kelpaa.
                    tall = (outer.sum(1) >= 5) & outer[:,7:].any(1)
                    if tall.mean() >= .7 and tall[0] and tall[-1] and outer[:,:3].any(1).mean() >= .6:
                        hidden.add(i)
                        break
                if i in hidden:
                    break
            if i in hidden:
                break

    return hidden


def clean_fronts(sp, segments, pts, heights, index, rings, box, opt):
    """Palauta uudet seinät ja kunkin korvaamat alkuperäiset indeksit."""
    if index is None or not segments:
        return []
    ends = np.array([[s.p0, s.p1] for s in segments])
    lengths = np.linalg.norm(ends[:, 1]-ends[:, 0], axis=1)
    axes = (ends[:, 1]-ends[:, 0])/np.maximum(lengths[:, None], 1e-9)
    straight = np.array(['kaari' not in s.info for s in segments])
    local = straight & (ends >= box[0]).all(axis=(1,2)) & (ends <= box[1]).all(axis=(1,2))
    measured = np.array([len(s.points) > 0 and not s.info.get("silta") for s in segments])
    # Älä hävitä liittymän päätepistettä: koskee myös pääteltyjä paloja ja kaaria.
    locked = np.zeros((len(segments), 2), bool)
    for i, pair in enumerate(ends):
        turns = (~straight) | (abs(axes @ axes[i]) < np.cos(np.radians(15)))
        turns[i] = False
        for k, end in enumerate(pair):
            locked[i,k] = np.any(np.linalg.norm(ends[turns]-end, axis=2) <= .36)

    hidden = interior_fragments(segments, ends, lengths, axes, local, locked, rings, pts, heights, index)
    # Muodosta yhdistettävät saumat lähimmästä alkaen. Pää pysyy ryhmässä vapaana
    # vain ulommassa päässä. Tarkista koko ryhmän suoruus aina uudestaan.
    usable = local & measured
    usable[list(hidden)] = False
    proposals = []
    snapped = np.array([s.snapped for s in segments])
    for i in np.flatnonzero(usable):
        peers = np.flatnonzero(usable & (snapped == snapped[i]) & (np.arange(len(segments)) > i) &
                               (abs(axes @ axes[i]) >= np.cos(np.radians(5))))
        for k, p in enumerate(ends[i]):
            outward = axes[i] * (2*k-1)
            if locked[i,k]:
                continue
            delta = ends[peers]-p
            near = (np.linalg.norm(delta, axis=2) <= 3.6) & (delta @ outward >= -.07)
            for row, h in zip(*np.where(near)):
                j = peers[row]
                if locked[j,h] or (2*h-1)*(axes[j] @ outward) > 0:
                    continue
                q = ends[j,h]
                if abs((q-p) @ [-outward[1],outward[0]]) <= .065:
                    proposals.append((np.linalg.norm(q-p), i,k,j,h))
    owner = np.arange(len(segments))
    groups = {i:[i] for i in np.flatnonzero(usable)}
    used = set()
    evidence = {}
    for gap,i,k,j,h in sorted(proposals):
        left, right = owner[i], owner[j]
        if left == right or (i,k) in used or (j,h) in used:
            continue
        members = groups[left]+groups[right]
        xy = ends[members].reshape(-1,2)
        pos = xy @ axes[i]
        a,b = xy[pos.argmin()],xy[pos.argmax()]
        d = (b-a)/np.linalg.norm(b-a)
        if np.max(abs((xy-a) @ [-d[1],d[0]])) > .055:
            continue
        p,q = ends[i,k], ends[j,h]
        # Myös lyhyt rako tarvitsee pisteet. 2 cm sallii mittaustarkkuudella yhteisen pään.
        if gap > .02:
            axis = (q-p)/gap
            along = (ends-p) @ axis
            side = (ends-p) @ [-axis[1],axis[0]]
            within = (along >= -.10) & (along <= gap+.10) & (abs(side) < .15)
            barrier = within.any(1) & (measured | ~straight)
            barrier[members] = False
            if np.any(barrier):
                continue
            v, rows = surface_columns(p,q,pts,heights,index,width=.07,step=.22)
            if not np.all((v.sum(1) >= 3) & v[:,:6].any(1)):
                continue
            evidence[i,k] = pts[rows,:2]
        groups[left] = members
        del groups[right]
        owner[members] = left
        used.update(((i,k),(j,h)))
    changes = [(None,[int(i)]) for i in sorted(hidden)]
    for members in groups.values():
        if len(members) < 2:
            continue
        xy = ends[members].reshape(-1,2)
        pos = xy @ axes[members[0]]
        a,b = xy[pos.argmin()],xy[pos.argmax()]
        d = (b-a)/np.linalg.norm(b-a)
        cloud = [segments[i].points for i in members]
        cloud.extend(evidence[i,k] for i in members for k in (0,1) if (i,k) in evidence)
        line = sp.Segment(a,b,d,float(a @ [-d[1],d[0]]),np.vstack(cloud),
                          snapped=all(segments[i].snapped for i in members))
        sp.wall_info([line],pts,heights,index,opt)
        if any(segments[i].info.get('mapSeed') for i in members):
            line.info['mapSeed'] = True
        # Mitattu sauma voi kattaa myös vanhan päätellyn siltajanan.
        # Poista se vain, jos molemmat päät ovat uuden janan sisällä samalla suoralla.
        bridge = ~measured & local & ~locked.any(axis=1)
        along = (ends-a) @ d
        lateral = np.abs((ends-a) @ [-d[1],d[0]])
        covered = bridge & (along.min(1) >= -.015) & (along.max(1) <= line.length+.015)
        covered &= (lateral.max(1) < .035) & (abs(axes @ d) >= np.cos(np.radians(5)))
        covered &= np.array([i not in hidden for i in range(len(segments))])
        extras = np.flatnonzero(covered)
        hidden.update(extras)
        members = members + extras.tolist()
        changes.append((line, [int(i) for i in members]))
    return changes


def fitted_front(origin, axis, normal, start, stop, depths, pts, heights, index):
    """Sovita karttasivulle erillinen ulkopinta myös ikkunoiden yläpuolelta."""
    width = stop - start
    if width < 0.22:
        return None
    a = origin + (start - 0.5) * axis
    b = origin + (stop + 0.5) * axis
    ids = index.box(np.minimum(a, b) - 0.9, np.maximum(a, b) + 0.9)
    delta = pts[ids, :2] - (a + b) / 2
    along, side = delta @ axis, delta @ normal
    middle = width / 2
    use = (abs(along) <= middle + 0.5) & (abs(side) <= 0.82)
    along, side, level = along[use], side[use], (heights[ids[use]] / 0.4).astype(int)
    cells = max(2, int(np.ceil(width / 0.36)))
    col = 1 + np.floor((along + middle) * cells / width).astype(int).clip(-1, cells)
    for slope in (0.0, -0.042, 0.042, -0.084, 0.084):
        y = side - slope * along
        bins = np.floor((y + 1.0) / 0.035).astype(int)
        valid = (bins >= 0) & (bins < 58)
        hist = np.zeros((cells + 2, 58, 30), bool)
        hist[col[valid], bins[valid], level[valid]] = True
        band = hist[:, :-2] | hist[:, 1:-1] | hist[:, 2:]
        offsets = -1.0 + (np.arange(band.shape[1]) + 1.5) * 0.035
        separate = np.min(depths) - (offsets + abs(slope) * middle) >= 0.21
        layers = band.sum(2)
        # Pinnan on jatkuttava myös tutkittavan välin molemmille puolille.
        continuous = (layers[1:-1].min(0) >= 3) & ((layers[1:-1] >= 4).mean(0) >= 0.75)
        on_both_sides = layers[[0, -1]].min(0) >= 4
        lower_sides = band[[0, -1], :, :5].any(2)
        tall_face = (layers[1:-1].min(0) >= 6) & (layers[[0, -1]].min(0) >= 6)
        shoulders = on_both_sides & (lower_sides.any(0) | tall_face)
        credible = (abs(offsets) <= 0.72) & separate & continuous & shoulders
        if credible.any():
            # Koko aineiston pisteillä tuettu ensisijainen taso. Vältä
            # viereisen ruudun valitsemista, jos itse julkisivu on tiheämpi.
            votes = layers[1:-1].mean(0) - 1.5 * abs(offsets)
            k = np.argmax(np.where(credible, votes, -1000))
            q = offsets[k] + slope * along
            match = abs(side - q) <= 0.065
            if match.sum() < 10:
                continue
            xy = np.column_stack([along[match], side[match]])
            tilt, off = np.polyfit(xy[:, 0], xy[:, 1], 1)
            if abs(tilt - slope) > 0.06:
                continue
            l0, l1 = off - tilt * middle, off + tilt * middle
            front = np.stack([origin + start * axis + l0 * normal, origin + stop * axis + l1 * normal])
            low_fraction = band[1:-1, k, :4].any(1).mean()
            return front, low_fraction
    return None


def map_outline(rings, low, high):
    """Etsi ulkoilmaan rajoittuvat sivut. Talojen yhteinen sauma ei ole ulkosivu."""
    prepared = []
    for ring in rings:
        lo, hi = ring.min(0), ring.max(0)
        if np.any(hi < low - 8) or np.any(lo > high + 8):
            continue
        starts, ends = ring, np.roll(ring, -1, axis=0)
        cross = starts[:, 1] != ends[:, 1]
        area = np.sum(starts[:, 0] * ends[:, 1] - starts[:, 1] * ends[:, 0])
        prepared.append((starts, ends, lo, hi, starts[cross], ends[cross], area))
    if not prepared:
        return None
    winding = np.sign(max(prepared, key=lambda r: abs(r[-1]))[-1])

    def filled(points):
        score = np.zeros(len(points), int)
        for _, _, lo, hi, a, b, area in prepared:
            rows = np.flatnonzero(((points >= lo) & (points <= hi)).all(1))
            for chunk in np.array_split(rows, 1 + len(rows) // 512):
                if not len(chunk):
                    continue
                x, y = points[chunk].T
                cuts = (a[:, 1] > y[:, None]) != (b[:, 1] > y[:, None])
                at = a[:, 0] + (y[:, None] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
                score[chunk] += int(np.sign(area) * winding) * (np.sum(cuts & (x[:, None] < at), axis=1) % 2)
        return score > 0

    spans, lengths, normals, samples, counts = [], [], [], [], []
    for starts, ends, *_ in prepared:
        for a, b in zip(starts, ends):
            if np.any(np.maximum(a, b) < low - 7) or np.any(np.minimum(a, b) > high + 7):
                continue
            delta = b - a
            length = np.linalg.norm(delta)
            if length < 0.04:
                continue
            count = max(1, int(np.ceil(length / 0.28)))
            d = delta / length
            spans.append(a)
            lengths.append(length)
            normals.append(np.array([-d[1], d[0]]))
            samples.append(a + ((np.arange(count) + 0.5) / count)[:, None] * delta)
            counts.append(count)
    if not spans:
        return None
    sample = np.vstack(samples)
    n = np.repeat(normals, counts, axis=0)
    side = filled(sample + 0.10 * n).astype(int) - filled(sample - 0.10 * n).astype(int)
    origin, axis, normal, extent = [], [], [], []
    first = 0
    for a, length, n, count in zip(spans, lengths, normals, counts):
        d = np.array([n[1], -n[0]])
        part = side[first : first + count]
        for sign in (-1, 1):
            for i, j in crop_runs(part == sign):
                origin.append(a + (length * i / count) * d)
                axis.append(d)
                normal.append(sign * n)
                extent.append(length * (j - i) / count)
        first += count
    if not origin:
        return None
    # Vierekkäisten rakennusten yhteinen sauma päättyy usein keskelle
    # yhtenäistä katujulkisivua. Yhdistä vain suoraan jatkuvat ulkosivut.
    a, d, n, length = (np.asarray(v) for v in (origin, axis, normal, extent))
    flip = (d[:, 0] * n[:, 1] - d[:, 1] * n[:, 0]) < 0
    a[flip] += d[flip] * length[flip, None]
    d[flip] *= -1
    end = a + d * length[:, None]
    live = np.ones(len(a), bool)
    for i in range(len(a)):
        if not live[i]:
            continue
        while True:
            near = np.linalg.norm(a - end[i], axis=1)
            options = np.flatnonzero(live & (near <= 0.23) & (d @ d[i] >= np.cos(np.radians(5))))
            options = options[(options != i) & (((end[options] - end[i]) @ d[i]) > 0.03)]
            if len(options) != 1:
                break
            j = options[0]
            if abs((end[j] - a[i]) @ n[i]) > 0.14:
                break
            end[i] = end[j]
            live[j] = False
        length[i] = np.linalg.norm(end[i] - a[i])
    # Edeltävä sivu voi olla taulukossa vasta seuraajansa jälkeen.
    for i in np.flatnonzero(live):
        delta = end[i] - a[i]
        length[i] = np.linalg.norm(delta)
        d[i] = delta / length[i]
        n[i] = [-d[i, 1], d[i, 0]]
    return (a[live], d[live], n[live], length[live]), filled


def doorway_back(p, pts, heights, index, bottom=0.32):
    # Oviaukon takapinnan alareunan on näyttävä pituus- ja korkeussuunnassa.
    # Yksittäiset listat ja vaakaleikkaukset eivät vielä osoita käyntiaukkoa.
    a, b = p
    length = np.linalg.norm(b - a)
    axis = (b - a) / length
    ids = index.box(np.minimum(a, b) - 0.30, np.maximum(a, b) + 0.30)
    xy = pts[ids, :2] - a
    x, y = xy @ axis, xy @ [-axis[1], axis[0]]
    h = heights[ids]
    ok = (x >= 0) & (x <= length) & (abs(y) < 0.28) & (h >= bottom) & (h < bottom + 1.8)
    cells = max(2, int(np.ceil(length / 0.24)))
    hist = np.zeros((cells, 14, 12), bool)
    hist[
        np.minimum(cells - 1, (x[ok] * cells / length).astype(int)),
        ((y[ok] + 0.28) / 0.04).astype(int).clip(0, 13),
        ((h[ok] - bottom) / 0.15).astype(int).clip(0, 11),
    ] = True
    band = hist[:, :-2] | hist[:, 1:-1] | hist[:, 2:]
    return ((band.sum(2) >= (7 if bottom > 1.0 else 5)).mean(0) >= 0.55).any()


def behind_facade(
    segments,
    fronts,
    pts,
    heights,
    index,
    rings,
    box,
    preserve=(),
    outer=None,
    replacements=None,
    outline=None,
):
    """Palauta poistot R1-viivojen indekseillä. fronts alkaa näillä viivoilla ja jatkuu karttasovitteilla."""
    if not segments or index is None:
        return {}
    ends = np.array([[s.p0, s.p1] for s in segments])
    if outline is None:
        outline = map_outline(rings, ends.min(axis=(0, 1)), ends.max(axis=(0, 1)))
    if outline is None:
        return {}
    (a, d, n, span), filled = outline
    lengths = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    mid = ends.mean(1)
    axis_of = (ends[:, 1] - ends[:, 0]) / np.maximum(lengths[:, None], 1e-9)
    inner = filled(mid)
    straight = [s for s in fronts if "kaari" not in s.info]
    front_ends = np.asarray([[s.p0, s.p1] for s in straight]).reshape(-1, 2, 2)
    measured = np.asarray([bool(len(s.points)) and not s.info.get("silta") for s in straight], bool)
    vectors = front_ends[:, 1] - front_ends[:, 0]
    front_axes = vectors / np.maximum(np.linalg.norm(vectors, axis=1)[:, None], 1e-9)
    cloud = outer if outer is not None else (pts, heights, index)
    drawn_count = sum("kaari" not in s.info for s in segments)
    raw_a = np.concatenate(rings)
    raw_b = np.concatenate([np.roll(r, -1, axis=0) for r in rings])
    raw_len = np.linalg.norm(raw_b - raw_a, axis=1)
    raw_dir = (raw_b - raw_a) / np.maximum(raw_len[:, None], 1e-8)

    def shared_edge(i):
        t = np.einsum("ij,ij->i", mid[i] - raw_a, raw_dir)
        q = raw_a + np.clip(t, 0, raw_len)[:, None] * raw_dir
        near = (abs(raw_dir @ axis_of[i]) > 0.96) & (np.linalg.norm(q - mid[i], axis=1) < 0.18)
        for j in np.flatnonzero(near):
            across = 0.20 * np.array([-raw_dir[j, 1], raw_dir[j, 0]])
            if filled(np.stack([q[j] + across, q[j] - across])).all():
                return True
        return False

    hidden = {}
    inner_tip = {}
    for i, s in enumerate(segments):
        if i in preserve or s.length > 5.000001 or s.length < 0.05 or not inner[i] or "kaari" in s.info:
            continue
        p = ends[i]
        if np.any(p < box[0]) or np.any(p > box[1]):
            continue
        delta = p[None, :, :] - a[:, None, :]
        t = np.einsum("ijk,ik->ij", delta, d)
        z = np.einsum("ijk,ik->ij", delta, n)
        alignment = abs(d @ ((p[1] - p[0]) / s.length))
        lo, hi = t.min(1), t.max(1)
        near = (z.max(1) < 6) & (lo >= -0.08) & (hi <= span + 0.08)
        parallel = near & (alignment >= np.cos(np.radians(15))) & (z.min(1) > 0.10)
        stub = near & (alignment <= np.sin(np.radians(25))) & (z.min(1) >= -0.36) & (z.max(1) >= 0.30)
        # Suojataan karttaan piirretty seinäsivu ja käännöksen pieli.
        aligned = (alignment >= np.cos(np.radians(15))) & (lo >= -0.13) & (hi <= span + 0.13)
        close_turn = (span <= 5.5) & (np.minimum(abs(lo), abs(span - hi)) <= 0.30) & (abs(z).max(1) < 0.85)
        if np.any(aligned & ((abs(z).max(1) < 0.14) | close_turn)):
            continue
        back, _ = surface_columns(p[0], p[1], pts, heights, index)
        door = doorway_back(p, pts, heights, index)
        grounded = door and back[:, :2].any(1).all()

        # Maahan asti mitatun sisäänkäynnin molemmat pieliseinät näkyvät
        # pilvessä, vaikka linjoittaja ei olisi piirtänyt niitä erikseen.
        def recessed(normal, depth):
            if not grounded or depth < 0.26 or (back[:, :6].sum(1) >= 3).mean() < 0.85:
                return False
            if back[:, :2].any(1).all() and not back[:, 7:].any():
                return True
            for tip in p:
                jamb, _ = surface_columns(
                    tip - 0.05 * normal,
                    tip - min(depth, 0.85) * normal,
                    pts,
                    heights,
                    index,
                    width=0.18,
                    step=0.22,
                )
                if not (jamb[:, :6].sum(1) >= 3).all():
                    return False
            return True

        def upper_opening(start, end):
            front, _ = surface_columns(start, end, pts, heights, index, width=0.10, step=0.20)
            lower, _ = surface_columns(p[0], p[1], pts, heights, index, width=0.075, step=0.20)
            vertical = lower[:, :5].sum(1)
            if (
                front[:, :5].any(1).mean() < 0.45
                and lower[:, :2].any(1).mean() >= 0.75
                and (vertical >= 1).all()
                and (vertical >= 3).mean() >= 0.65
            ):
                return True
            if front[:, :7].any(1).mean() >= 0.70:
                return False
            return door or doorway_back(p, pts, heights, index, bottom=1.6)

        def at_passage(root, axis):
            sides = []
            for sign in (-1, 1):
                limb, _ = surface_columns(
                    root + sign * 0.12 * axis,
                    root + sign * 1.22 * axis,
                    pts,
                    heights,
                    index,
                    width=0.16,
                    step=0.20,
                )
                sides.append((limb[:, :6].sum(1) >= 2).mean())
            guard = 0.55 if back[:, :2].any(1).mean() >= 0.22 else 0.49
            return min(sides) < guard and max(sides) > 0.66 and not shared_edge(i)

        for k in np.flatnonzero(parallel | stub):
            is_stub = stub[k]
            start, end = lo[k], hi[k]
            if is_stub:
                root = t[k, np.argmin(z[k])]
                start, end = root - 0.45, root + 0.45
                if start < 0 or end > span[k]:
                    continue
            # Estetään poistaminen toisen, lähempänä olevan ulkosivun yli tai vierestä.
            tm = np.einsum("ij,ij->i", mid[i] - a, d)
            distance = np.linalg.norm(mid[i] - (a + np.clip(tm, 0, span)[:, None] * d), axis=1)
            if distance[k] > distance.min() + 0.28:
                continue
            axis, normal = d[k], n[k]
            fp = front_ends - a[k]
            u, v = fp @ axis, fp @ normal
            eligible = (
                (abs(front_axes @ axis) >= np.cos(np.radians(12)))
                & (u.min(1) <= end + 0.1)
                & (u.max(1) >= start - 0.1)
            )
            # Valmis ulkoseinä tai karttasovite. Koko välin on peityttävä samalla ulkopinnalla.
            step = max(2, int(np.ceil((end - start) / 0.15)) + 1)
            samples = np.linspace(start, end, step)
            # Valitse toinen, kartan suuntainen linja. Määritä sen
            # sijainti juuri tutkittavassa kohdassa, ei koko sivun keskeltä.
            slope = (v[:, 1] - v[:, 0]) / np.where(abs(u[:, 1] - u[:, 0]) > 0.001, u[:, 1] - u[:, 0], 1.0)
            at = v[:, 0] + slope * ((start + end) / 2 - u[:, 0])
            eligible &= abs(at) <= 0.78
            for j in np.flatnonzero(eligible):
                offset = at[j]
                if is_stub:
                    if abs(z[k].min() - offset) > 0.30 or z[k].max() < offset + 0.28:
                        continue
                elif np.min(z[k] - (v[j, 0] + slope[j] * (t[k] - u[j, 0]))) < 0.16:
                    continue
                peers = eligible & (abs(at - offset) < 0.12)
                cover = (samples[:, None] >= u[peers].min(1) - 0.09) & (
                    samples[:, None] <= u[peers].max(1) + 0.09
                )
                seen = cover.any(1)
                drawn = np.flatnonzero(peers) < drawn_count
                existing = np.all(cover[:, drawn].any(1))
                if not is_stub and z[k].mean() < 0.32 and not existing:
                    continue
                if seen.mean() < 0.55:
                    continue
                x = a[k] + offset * normal
                fit, _ = surface_columns(
                    x + start * axis, x + end * axis, pts, heights, index, width=0.095, step=0.38
                )
                backed = fit.sum(1) >= 4
                low = fit[:, :3].any(1)
                full = np.all(cover[:, measured[peers]].any(1))
                if not (backed.all() or (full and (existing or backed.mean() >= 0.65))):
                    continue
                # Pielien välissä pelkkä yläpalkki ei osoita suljettua
                # ulkoseinää. Säilytä maan tasalle avoimen syvennyksen takaseinä.
                if not is_stub and low.mean() < 0.5:
                    if ((z[k].mean() - offset > 0.58 or full) and back[:, :2].any(1).mean() >= 0.35) or fit[
                        :, :6
                    ].any(1).sum() == 0:
                        continue
                if is_stub and not (existing and full) and not fit[:, :6].any(1).all():
                    continue
                if upper_opening(x + start * axis, x + end * axis) or (
                    not is_stub and recessed(normal, z[k].mean() - offset)
                ):
                    continue
                if is_stub and at_passage(x + 0.5 * (start + end) * axis, axis):
                    continue
                if is_stub:
                    inner_tip[i] = np.argmax(z[k])
                hidden[i] = ("stub" if is_stub else "parallel") + ("" if full else "-fit")
                break
            if i in hidden:
                break
            if is_stub:
                fit = fitted_front(a[k], axis, normal, start, end, [z[k].max()], *cloud)
                if fit is not None:
                    face, low_fraction = fit
                    offset = ((face - a[k]) @ normal).mean()
                    if (
                        not at_passage(face.mean(0), axis)
                        and not upper_opening(*face)
                        and abs(z[k].min() - offset) <= 0.30
                        and z[k].max() >= offset + 0.28
                        and low_fraction >= 0.5
                    ):
                        hidden[i] = "stub-surface"
                        inner_tip[i] = np.argmax(z[k])
                        break
                continue
            if z[k].min() < 0.32:
                continue
            # Erillinen kartalle sovitettu ulkopinta: hae koko janan pituinen
            # pinnan huippu ja todelliset sivu- sekä korkeusnäytteet joka solussa.
            fit = fitted_front(a[k], axis, normal, start, end, z[k], *cloud)
            if fit is None and outer is not None:
                fit = fitted_front(a[k], axis, normal, start, end, z[k], pts, heights, index)
            if fit is not None:
                face, low_fraction = fit
                # Jos taaemman pinnan molemmat pieliseinät ovat mitattuja,
                # säilytä syvennyksen maahan asti ulottuva takaseinä.
                toward = np.einsum("ijk,k->ij", ends - p.mean(0), normal).min(1) < -0.22
                turns = abs(axis_of @ axis_of[i]) < 0.70
                jambs = np.linalg.norm(ends[:, :, None] - p, axis=3).min(1) < 0.23
                if (jambs & (toward & turns)[:, None]).any(0).all():
                    if back[:, :3].any(1).mean() >= 0.55:
                        continue
                # Jos sovite on ainoa etupinta, lisää sen mitattu osuus.
                # Avoin sisäänkäynti ja päällekkäiset ulkosivut on suojattava.
                front_offset = ((face - a[k]) @ normal).mean()
                if upper_opening(*face) or recessed(normal, z[k].mean() - front_offset):
                    continue
                tracks = eligible[:drawn_count] & (abs(at[:drawn_count] - front_offset) < 0.16)
                overlap = np.maximum(
                    0, np.minimum(end, u[:drawn_count].max(1)) - np.maximum(start, u[:drawn_count].min(1))
                )
                if not np.any(tracks & (overlap > 0.08)):
                    if low_fraction < 0.4 and door and back[:, :2].any(1).mean() >= 0.55:
                        continue
                    # Pelkkä ylemmän seinän mittaus ei oikeuta vetämään uutta
                    # viivaa syvän alikulkukohdan eteen. Matala lähisovite
                    # saa korjata enintään 35 cm sivusiirtymän.
                    nearby = np.max(z[k] - (face - a[k]) @ normal) <= 0.35
                    if replacements is not None and (low_fraction >= 0.4 or (nearby and not door)):
                        replacements[i] = face
                hidden[i] = "parallel-surface"
            if i in hidden:
                break
    protect_returns(segments, ends, axis_of, lengths, inner, preserve, box, (a, d, span), hidden, inner_tip)
    if replacements is not None:
        for i in replacements.keys() - hidden.keys():
            del replacements[i]
    return hidden


def protect_returns(segments, ends, axis_of, lengths, inner, preserve, box, perimeter, hidden, inner_tip):
    """Seuraa lyhyttä sisäseinän ketjua ja säilytä oikeaan seinäsivuun liittyvät päät."""
    a, d, span = perimeter

    def boundary_distance(point):
        t = np.einsum("ij,ij->i", point - a, d)
        return np.linalg.norm(point - a - np.clip(t, 0, span)[:, None] * d, axis=1).min()

    roots = [i for i, reason in hidden.items() if reason.startswith("stub")]
    # Tynkä voi olla jaettu peräkkäisiin pätkiin. Seuraa saumasta vain
    # samaa suoraa saman viiden metrin matkalla, karttakäännöksen yli ei jatketa.
    for i in roots:
        root, tip = ends[i]

        if boundary_distance(root) > boundary_distance(tip):
            root, tip = tip, root
        direction = (tip - root) / segments[i].length
        for _ in range(len(segments)):
            candidates = []
            for j, s in enumerate(segments):
                if (
                    j in hidden
                    or j in preserve
                    or not inner[j]
                    or "kaari" in s.info
                    or s.length > 5
                    or np.any(ends[j] < box[0])
                    or np.any(ends[j] > box[1])
                ):
                    continue
                q = ends[j]
                pos = (q - root) @ direction
                if (
                    pos.max() > 5
                    or pos.max() < np.linalg.norm(tip - root) + 0.1
                    or np.linalg.norm(q - tip, axis=1).min() > 0.30
                ):
                    continue
                if (
                    abs((q[1] - q[0]) @ direction) < 0.97 * s.length
                    or np.max(abs((q - root) @ [-direction[1], direction[0]])) > 0.25
                ):
                    continue
                end = q[pos.argmax()]
                if boundary_distance(end) < 0.30:
                    continue
                candidates.append((j, end))
            if len(candidates) != 1:
                break
            j, tip = candidates[0]
            hidden[j] = "stub-chain"
            inner_tip[j] = np.linalg.norm(ends[j] - root, axis=1).argmax()
    # Älä katkaise mitattua sisäänvedettyä seinäsivua. Yhteen sen päähän voi
    # liittyä lyhyt liitos ja tämän päähän pieliseinä. Ratkaise ketju loppuun asti.
    while hidden:
        changed = False
        retained = np.array([j not in hidden for j in range(len(segments))])
        for i in list(hidden):
            if i in inner_tip:
                tip = ends[i, inner_tip[i]]
                turns = abs(axis_of @ axis_of[i]) < 0.8
                if np.any(
                    turns & (retained | (lengths < 0.32)) & (np.linalg.norm(ends - tip, axis=2).min(1) < 0.22)
                ):
                    del hidden[i]
                    changed = True
                    continue
            points = ends[i, inner_tip[i] : inner_tip[i] + 1] if i in inner_tip else ends[i]
            for point in points:
                nearby = np.linalg.norm(ends - point, axis=2).min(1) <= 0.27
                if np.any(
                    nearby
                    & retained
                    & ((abs(axis_of @ axis_of[i]) > 0.95) | (lengths > 5.0) | (lengths[i] < 0.32))
                ):
                    del hidden[i]
                    changed = True
                    break
        if not changed:
            break


def passage_behind(a, b, inward, pts, heights, index, depth=2.5):
    """Katettu kulkuaukko: aukon takana on katto, eikä matalaa takaseinää näy 2,5 m:n syvyyteen asti.
    Ovisyvennyksen takaseinä näkyy pisteinä koko leveydeltä. Pisteetön väli (ikkuna, katve) ei ole käytävä."""
    width = np.linalg.norm(b - a)
    if width < .9 or index is None:
        return False
    axis = (b - a) / width
    corners = np.array([a, b, a + inward * depth, b + inward * depth])
    ids = index.box(corners.min(0) - .2, corners.max(0) + .2)
    rel = pts[ids, :2] - a
    u, v, h = rel @ axis, rel @ inward, heights[ids]
    cells = max(2, int(np.ceil(.6 * width / .2)))
    bins = int(np.ceil(depth / .1))
    m = (u > .2 * width) & (u < .8 * width) & (v > .15) & (v < depth) & (h < 2.4)
    grid = np.zeros((bins, cells), bool)
    grid[np.minimum(bins - 1, (v[m] / .1).astype(int)), np.minimum(cells - 1, ((u[m] - .2 * width) / (.6 * width) * cells).astype(int))] = True
    # Takaseinä voi olla vino tai porrastettu: kolmen syvyysvälin kaista.
    band = grid[:-2] | grid[1:-1] | grid[2:]
    if (band.mean(1) >= .5).any():
        return False
    # Katto: pisteitä yli 2,4 m:n korkeudella suurimmassa osassa aukon takaista aluetta.
    # Karttaohjauksen otos on harva (5 M pistettä koko pilvestä): 40 cm:n ruudut.
    rows = int(np.ceil((depth - .3) / .4))
    across = max(2, int(np.ceil(.8 * width / .4)))
    c = (u > .1 * width) & (u < .9 * width) & (v > .3) & (v < depth) & (h >= 2.4)
    roof = np.zeros((rows, across), bool)
    roof[np.minimum(rows - 1, ((v[c] - .3) / .4).astype(int)), np.minimum(across - 1, ((u[c] - .1 * width) / (.8 * width) * across).astype(int))] = True
    return roof.mean() >= .5


def double_behind(i, ends, directions, size, midpoints, starts, axes, normals, lengths, front, share=.9):
    """Viivan i edessä 0,25 m … DOUBLE_BAND päässä on vähintään share pituudesta front-joukon viiva."""
    middle = midpoints[i] - starts
    t = np.clip((middle * axes).sum(1), 0, lengths)
    distance = np.linalg.norm(middle - t[:, None] * axes, axis=1)
    distance[abs(axes @ directions[i]) < np.cos(np.radians(10))] = np.inf
    j = np.argmin(distance)
    if distance[j] > 1.5:
        return False
    outward = -normals[j]
    n = len(ends)
    k_ok = front & (abs(directions @ directions[i]) >= np.cos(np.radians(10))) & (np.arange(n) != i)
    if not k_ok.any():
        return False
    samples = ends[i, 0] + ((np.arange(20) + .5) / 20)[:, None] * (ends[i, 1] - ends[i, 0])
    cover = np.zeros(20, bool)
    for k in np.flatnonzero(k_ok):
        # Etäisyys etuviivaan näytteen kohdalla: pitkä etuviiva voi olla hieman vinossa.
        normal_k = np.array([-directions[k, 1], directions[k, 0]])
        if normal_k @ outward < 0:
            normal_k = -normal_k
        offset = (ends[k, 0] - samples) @ normal_k
        along = (samples - ends[k, 0]) @ directions[k]
        cover |= (along >= -.05) & (along <= size[k] + .05) & (offset >= .25) & (offset <= DOUBLE_BAND)
    return cover.mean() >= share


def straight_outline(segments, outline, box, protected, fits=(), open_behind=None):
    """Lyhyet karttarajan taakse jäävät osat ja suorien pielten väliset aukot."""
    (starts, axes, normals, lengths), filled = outline
    ends = np.array([[s.p0, s.p1] for s in segments])
    delta = ends[:, 1] - ends[:, 0]
    size = np.linalg.norm(delta, axis=1)
    directions = delta / np.maximum(size[:, None], 1e-9)
    # Näytteistä myös uloimmat ovat hieman viivan sisällä: karttareunalta
    # alkavan poikkiviivan ensimmäinen piste saa osua itse rajalle.
    midpoints = ends.mean(1)
    inside = filled(midpoints)
    local = (ends >= box[0]).all(axis=(1, 2)) & (ends <= box[1]).all(axis=(1, 2))
    hidden = {}
    outer_cover = set()
    measured = np.array([len(s.points) > 0 and not s.info.get("silta") for s in segments])
    supports = [[] for _ in starts]
    facade_ends = np.array([[s.p0, s.p1] for s in fits] + [ends[i] for i,s in enumerate(segments) if "kaari" not in s.info]).reshape(-1,2,2)
    facade_delta = facade_ends[:, 1] - facade_ends[:, 0]
    facade_axes = facade_delta / np.maximum(np.linalg.norm(facade_delta, axis=1)[:, None], 1e-9)
    for i, (p, q) in enumerate(ends):
        if not local[i] or "kaari" in segments[i].info:
            continue
        along = ((ends[i, :, None] - starts) * axes).sum(2)
        depth = ((ends[i, :, None] - starts) * normals).sum(2)
        # Etäisyys lähimpään todelliseen äärelliseen ulkosivuun.
        middle = (p + q) * .5 - starts
        t = np.clip((middle * axes).sum(1), 0, lengths)
        distance = np.linalg.norm(middle - t[:, None] * axes, axis=1)
        j = np.argmin(distance)
        cosine = abs(axes @ directions[i])
        parallel = cosine >= np.cos(np.radians(5))
        on_edge = (along.min(0) >= -.18) & (along.max(0) <= lengths + .18)
        if measured[i]:
            candidates = np.flatnonzero(parallel & on_edge & (abs(depth).max(0) <= .48))
            if len(candidates):
                k = candidates[np.argmin(distance[candidates])]
                supports[k].append(i)
        if i in protected or size[i] > 5 or not inside[i]:
            continue
        # Säilytä kartan oma käännös ja sitä seuraava julkisivu. Sivun
        # projektion tulee mahtua yhdelle suoralle ulkoreunalle.
        # Äärellinen reuna, myös silloin kun lähin kartan kärki kuuluu
        # toiseen lyhyeen sivuun. Yhteistä rakennussaumaa ei käytetä etureunana.
        # Kun mitattu nurkka seuraa karttakärkeä kummallakin sivulla,
        # viereisen seinän sovite ei saa lyhentää nurkkaan päättyvää seinää.
        if distance[j] < .35 and cosine[j] >= .97:
            mapped_corner = False
            for tip in (p, q):
                at_tip = np.minimum(np.linalg.norm(tip-starts, axis=1),
                                    np.linalg.norm(tip-starts-lengths[:, None]*axes, axis=1)) <= .40
                turns = at_tip & (abs(axes @ axes[j]) < np.cos(np.radians(24)))
                if not turns.any():
                    continue
                linked = (np.linalg.norm(ends-tip, axis=2).min(1) <= .16) & measured & (size >= .50)
                linked &= abs(directions @ directions[i]) < np.cos(np.radians(24))
                if linked.any() and np.max(abs(directions[linked] @ axes[turns].T)) >= np.cos(np.radians(12)):
                    mapped_corner = True
                    break
            if mapped_corner:
                continue
        parallel_front = False
        if cosine[j] > np.cos(np.radians(20)):
            along_front = (facade_ends - p) @ directions[i]
            depth_front = (facade_ends - starts[j]) @ normals[j]
            parallel_front = np.any((abs(facade_axes @ directions[i]) > np.cos(np.radians(10))) &
                                    (along_front.min(1) < .18) & (along_front.max(1) > size[i]-.18) &
                                    (depth_front.max(1) < depth[:, j].min() - .11) & (depth_front.min(1) >= -.40))
        if parallel_front:
            outer_cover.add(i)
        # Kun kartta tekee porrastuksen tai kaaren, lyhyt julkisivupala
        # voi olla vinossa lähimpään yksittäiseen karttasegmenttiin nähden.
        # Sekä päät että niiden lähimmät suunnat kuuluvat samaan käännökseen.
        corner_distance = np.minimum(np.linalg.norm(middle, axis=1), np.linalg.norm(middle - lengths[:,None]*axes, axis=1))
        at_turn = (corner_distance < 1.25) & (distance < 1.15)
        follows_turn = np.any(at_turn & (cosine > np.cos(np.radians(16)))) and np.any(at_turn & (cosine < np.cos(np.radians(24))))
        # Käännöksen julkisivu kulkee käännöksen suuntaisen sivun lähellä tai liittyy
        # mitattuun seinään molemmista päistään. Ulokkeen sisään jäävä vino viiva ei.
        if follows_turn:
            along_turn = np.min(np.where(at_turn & (cosine > np.cos(np.radians(16))), distance, np.inf))
            other = measured & (np.arange(len(ends)) != i)
            linked = all(np.any(other & (np.linalg.norm(ends - tip, axis=2).min(1) <= .3)) for tip in (p, q))
            follows_turn = along_turn <= .5 or linked
        if follows_turn and not parallel_front and (np.any(corner_distance < .78) or distance[j] > .60 and lengths[j] < 3):
            continue
        # Lyhyt kartan sivu (pyöreä torni): sen suuntainen julkisivupala säilyy. Ei kuitenkaan yli 0,5 m
        # sivusta osunut karttasovite: se on ulokkeen alle tai tyhjään tilaan osunut harva pinta.
        if (lengths[j] < 1.3 and distance[j] < 1.5 and cosine[j] > .92 and (distance[j] < .35 or not parallel_front)
                and not (segments[i].info.get("mapSeed") and distance[j] > SEED_OFFSET)):
            continue
        stub = cosine[j] < .5 and depth[:,j].max() > .25 and depth[:,j].min() >= -.18
        if distance[j] > 6 or (distance[j] < .65 and (not on_edge[j] or (not stub and depth[:,j].mean() < .16))):
            continue
        if distance[j] < (.46 if segments[i].info.get("mapSeed") and size[i] > 2 else .34) and cosine[j] > np.cos(np.radians(15)) and not parallel_front:
            continue
        if distance[j] < .65 and min(t[j], lengths[j] - t[j]) < .22:
            continue
        # Kartan lähellä kääntyvän pitkän julkisivun pää ja sen lyhyt
        # paluu muodostavat saman nurkan myös keilauksen sivusiirtymällä.
        if min(np.linalg.norm(middle[j]), np.linalg.norm(middle[j] - lengths[j]*axes[j])) <= 2.1:
            connected = np.linalg.norm(ends[:, :, None] - ends[i], axis=3).min(axis=(1, 2)) <= .16
            if np.any(connected & (size > 5) & (abs(directions @ directions[i]) < .65)):
                continue
        hidden[i] = "shortMapInterior"

    # Päätelty kaksoisviiva: pisteetön viiva, jonka edessä kulkee mitattu julkisivu vähintään puolelta
    # pituudelta. Se ei ole seinää eikä se suojaa ketjuna takanaan olevia viivoja (esim. portin
    # syvennystä). Jos sen eteen jää aukko, keep_uncovered sulkee aukon tai palauttaa viivan.
    straight = np.array(["kaari" not in s.info for s in segments])
    doubles = set()
    for i in np.flatnonzero(local & inside & straight & ~measured):
        if i not in protected and double_behind(i, ends, directions, size, midpoints, starts, axes, normals, lengths,
                                                straight & measured & ~np.isin(np.arange(len(ends)), list(hidden)), DOUBLE_SHARE):
            doubles.add(int(i))

    # Lyhyt päätepala voi jatkaa usean metrin sisäänvedettyä julkisivua.
    # Suojaa samaan suoraan liittyvä ketju sen kokonaispituudella.
    neighbours = [[] for _ in ends]
    for i in range(len(ends)):
        distances = np.linalg.norm(ends - ends[i, 0], axis=2)
        distances = np.minimum(distances, np.linalg.norm(ends - ends[i, 1], axis=2))
        aligned = abs(directions @ directions[i]) >= np.cos(np.radians(9))
        on_line = (abs((ends - ends[i,0]) @ [-directions[i,1],directions[i,0]]).min(1) <= .12)
        # Porttikäytävän seinä voi olla katkonainen: myös enintään 0,5 m:n välit.
        neighbours[i] = [k for k in np.flatnonzero((distances.min(1) <= CHAIN_GAP) & aligned & on_line) if k not in doubles]
    visited = set()
    for seed in list(hidden):
        if seed in visited or seed in doubles:
            continue
        group, pending = set(), [seed]
        while pending:
            i = pending.pop()
            if i not in group:
                group.add(i)
                pending.extend(neighbours[i])
        visited.update(group)
        if np.ptp(ends[list(group)].reshape(-1, 2) @ directions[seed]) > CHAIN_LENGTH:
            for i in group:
                if i not in outer_cover:
                    hidden.pop(i, None)

    for i in doubles:
        hidden[i] = "parallelBehindFront"
    # Rinnakkainen kaksoisviiva: sen edessä 0,3-1,0 m:n päässä on koko pituudelta tulokseen
    # jäävä julkisivuviiva. Tämä koskee myös ketjun osaa ja kierroksen 1 yhdistämää viivaa.
    front = np.array([k not in hidden and "kaari" not in segments[k].info for k in range(len(ends))])
    for i in range(len(ends)):
        if i in hidden or not local[i] or size[i] > 5 or not inside[i] or "kaari" in segments[i].info:
            continue
        if double_behind(i, ends, directions, size, midpoints, starts, axes, normals, lengths, front):
            hidden[i] = "parallelBehindFront"

    gaps, steps = [], []
    for j, candidates in enumerate(supports):
        rows = []
        for i in candidates:
            if i in hidden:
                continue
            ts = (ends[i] - starts[j]) @ axes[j]
            l, r = np.argsort(ts)
            rows.append((ts[l], ts[r], i, l, r))
        previous = None
        for row in sorted(rows):
            if previous is not None:
                gap = row[0] - previous[1]
                a = ends[previous[2], previous[4]]
                b = ends[row[2], row[3]]
                d = directions[previous[2]]
                # K1:n 5 asteen suunta ja 5,5 cm suoruus koskevat myös
                # pisteetöntä aukkoa. Kumpikin pieliseinä on samaa karttasivua.
                points = np.vstack((ends[previous[2]], ends[row[2]]))
                order = np.argsort(points @ axes[j])
                line = points[order[-1]] - points[order[0]]
                line /= np.linalg.norm(line)
                bend = np.max(abs((points-points[order[0]]) @ [-line[1], line[0]]))
                lateral = abs((b-a) @ [-d[1], d[0]])
                parallel = abs(d @ directions[row[2]]) >= np.cos(np.radians(5))
                straight = bend <= .055 and lateral <= .065
                # Eri syvyisten julkisivuosien väli suljetaan vain, jos sen takana on
                # piilotettu syvennyksen takaseinä. Silta yhdistää osien päät.
                recess = (not straight and parallel and .3 < gap <= OPENING_WIDTH and bend <= .2 and lateral <= .2
                          and recess_back(a, b, normals[j], list(hidden), ends, directions))
                if .05 < gap <= OPENING_WIDTH and parallel and (straight or recess):
                    # Jo olemassa oleva linja voi kattaa aukon osittain tai kokonaan.
                    # Älä aseta toista sovitetta sen päälle.
                    along = (ends-a) @ axes[j]
                    side = abs((ends-a) @ normals[j])
                    overlap = (along.max(1) > .035) & (along.min(1) < gap-.035) & (side.max(1) < .13)
                    overlap &= abs(directions @ axes[j]) >= np.cos(np.radians(10))
                    overlap[[previous[2], row[2], *hidden]] = False
                    returns = (abs(directions @ axes[j]) < .5) & (size > 5)
                    enters = ((ends - a) @ normals[j]).max(1) > 5
                    at_jamb = np.minimum(np.linalg.norm(ends-a, axis=2), np.linalg.norm(ends-b, axis=2)).min(1) < .20
                    passage = open_behind is not None and open_behind(a, b, normals[j])
                    if not overlap.any() and not np.any(returns & enters & at_jamb) and not passage:
                        if straight:
                            gaps.append((previous[2], a, row[2], b))
                        else:
                            steps.append((a, b))
            if previous is None or row[1] > previous[1]:
                previous = row
    return hidden, gaps, steps


def recess_back(a, b, inward, hidden, ends, directions):
    """Aukon takana 0,1-1,5 m:n syvyydellä piilotettu, aukon suuntainen takaseinä yli puolella leveydestä."""
    width = np.linalg.norm(b - a)
    axis = (b - a) / width
    for k in hidden:
        if abs(directions[k] @ axis) < np.cos(np.radians(10)):
            continue
        t = (ends[k] - a) @ axis
        depth = (ends[k] - a) @ inward
        if depth.min() < .1 or depth.max() > RECESS_DEPTH:
            continue
        if min(t.max(), width) - max(t.min(), 0.) >= .5 * width:
            return True
    return False


def bridge_steps(sp, steps):
    """Päätellyt sillat eri syvyisten julkisivuosien väliin."""
    out = []
    for p, q in steps:
        length = float(np.linalg.norm(q - p))
        u = (q - p) / length
        out.append((sp.Segment(p, q, u, p @ [-u[1], u[0]], np.empty((0, 2)), snapped=True,
                               info={"silta": True, "mapOpening": [[0., length]]}), []))
    return out


def upper_cover(a, b, upper, width=.25, low=None):
    """Osuus sillan a-b 0,2 m:n väleistä, joissa on vähintään kolme yläjulkisivun pistettä enintään width päässä."""
    pts, heights, index = upper
    length = np.linalg.norm(b - a)
    if length < 1e-6 or index is None:
        return 0.
    u = (b - a) / length
    ids = index.box(np.minimum(a, b) - width - .05, np.maximum(a, b) + width + .05)
    rel = pts[ids, :2] - a
    along, side = rel @ u, rel @ [-u[1], u[0]]
    use = (along >= 0) & (along < length) & (abs(side) <= width) & (heights[ids] >= (FACADE_UPPER if low is None else low))
    cells = max(1, int(np.ceil(length / .2)))
    count = np.bincount(np.minimum(cells - 1, (along[use] / .2).astype(int)), minlength=cells)
    return float((count >= 3).mean())


def jamb_side(a, u, out, lo, hi, beyond, upper):
    """Sillan pään pielialue: sillan suoralla (alku a, suunta u, ulospäin out) välillä lo..hi m JAMB_CELL-levyisinä
    sarakkeina JAMB_CELL / 2 välein. Sarakkeessa on pieli, kun sillan tasossa (JAMB_BAND) on vähintään JAMB_POINTS
    pistettä korkeudella JAMB_LOW-JAMB_HIGH eikä sen läpi näe: tason takana (2 * JAMB_BAND-JAMB_DEEP) on korkeudella
    JAMB_LOW-JAMB_TOP pisteitä enintään JAMB_SEE kertaa tason pisteiden määrä. Pilarin tai pielen takana on muuri;
    ohuen esineen (pylväs, syöksytorvi) ohi, aidan tai ihmisen yli ja kyltin alta näkyy syvemmälle. Sarakkeessa on
    läpinäkymä, kun sen takana on vähintään JAMB_POINTS pistettä. Peitetty (esim. auto tai kyltti edessä) tai harva
    sarake ei ole kumpaakaan. beyond(keskikohdat): sillan pään ulkopuoliset sarakkeet.
    Palauttaa "pieli", "auki" (ei pieltä, ja läpinäkymä vähintään JAMB_OPEN osuudella ulkopuolisista sarakkeista)
    tai None (ei näyttöä kumpaankaan suuntaan)."""
    pts, heights, index = upper
    if hi - lo < 1e-6 or index is None:
        return None
    p, q = a + lo * u, a + hi * u
    ids = index.box(np.minimum(p, q) - JAMB_DEEP - .05, np.maximum(p, q) + JAMB_DEEP + .05)
    rel = pts[ids, :2] - a
    t, s, h = rel @ u, rel @ out, heights[ids]
    half = JAMB_CELL / 2
    cells = max(2, int(np.ceil((hi - lo) / half)))
    use = (t >= lo) & (t < hi) & (h >= JAMB_LOW) & (h < JAMB_TOP)
    cell = np.minimum(cells - 1, ((t[use] - lo) / half).astype(int))
    s, h = s[use], h[use]
    plane = abs(s) <= JAMB_BAND

    def count(mask):
        # Sarake = kaksi vierekkäistä puolikasta: kapea pieli ei jää kahden sarakkeen rajalle.
        n = np.bincount(cell[mask], minlength=cells)
        return n[:-1] + n[1:]
    wall, tall = count(plane & (h < JAMB_HIGH)), count(plane)
    seen = count((s <= -2 * JAMB_BAND) & (s >= -JAMB_DEEP))
    if np.any((wall >= JAMB_POINTS) & (seen <= JAMB_SEE * tall)):
        return "pieli"
    outside = beyond(lo + (np.arange(cells - 1) + 1) * half)
    if outside.any() and np.mean(seen[outside] >= JAMB_POINTS) >= JAMB_OPEN:
        return "auki"
    return None


def ground_jambs(ends, start, axis, side_length, upper, out):
    """Maantason seinä sillan tasossa sen kummallakin puolella kartan sivun matkalla (holvin pilarit, portin tai oven
    pielet, viereinen julkisivu), pielen lähin reuna enintään OPENING_WIDTH päässä sillan toisesta päästä. Erkkerin
    tai ulokkeen alla maantason seinä on syvemmällä: sillan tasossa ei ole pieltä, ja sen läpi näkyy syvemmälle
    (jamb_side). Palauttaa (vasen, oikea): kummallekin "pieli", "auki" tai None (ei näyttöä)."""
    a, b = ends
    length = np.linalg.norm(b - a)
    if length < 1e-6:
        return None, None
    u = (b - a) / length
    # Sillan normaali ulospäin (silta voi poiketa kartan sivun suunnasta).
    out = np.array([-u[1], u[0]]) * (1. if np.array([-u[1], u[0]]) @ out >= 0 else -1.)
    side = sorted([(start - a) @ u, (start + side_length * axis - a) @ u])
    reach = OPENING_WIDTH + JAMB_CELL
    return (jamb_side(a, u, out, max(side[0] - .3, length - reach), .4, lambda t: t < 0, upper),
            jamb_side(a, u, out, length - .4, min(side[1] + .3, reach), lambda t: t > length, upper))


def facade_bridge(p, q, start, axis, side_length, upper, outside, front, log=None):
    """Silta kartan ulkosivulle piilotetun viivan p-q eteen, jos sivulla on yläjulkisivu.

    Esim. holvattu maantasokerros tai ovisyvennys yläjulkisivun alla: takaseinä jää piiloon ja julkisivu
    jatkuu yhtenäisenä yläjulkisivun tasossa. Sillan päät liitetään sivun suuntaisten näkyvien julkisivuviivojen
    päihin enintään BRIDGE_REACH päästä; vähintään toisen pään on liityttävä. Siltaa ei tehdä, kun sillan päässä
    ei ole maantason pieltä ja sillan tason läpi näkyy syvemmälle (ground_jambs: erkkerin tai ulokkeen alla
    maantason seinä on syvemmällä; log["jambs"]), erkkerin lyhyelle sivulle (FACADE_SIDE: ainoa suoja, kun pisteet
    eivät kerro pielestä kumpaankaan suuntaan), katoksen reunaan (yläjulkisivua myös 6 m:n korkeudella)
    eikä rakennusten yhteiselle sivulle (sivun takana on toinen rakennus). front: näkyvät viivat [[a, b], ...]."""
    if side_length < FACADE_SIDE:
        return None
    normal = np.array([-axis[1], axis[0]])
    ta, tb = sorted([(p - start) @ axis, (q - start) @ axis])
    ta, tb = max(ta, 0.), min(tb, side_length)
    if tb - ta < .3:
        return None
    out = -normal if ((p + q) * .5 - start) @ normal > 0 else normal
    a, b = start + ta * axis, start + tb * axis
    sample = a + np.linspace(0, 1, 8)[:, None] * (b - a)
    exterior = float(np.mean(outside(sample + .5 * out)))
    share = upper_cover(a, b, upper)
    # Yläjulkisivu, ei katos: pisteitä myös kahden kerroksen korkeudella.
    tall = upper_cover(a, b, upper, low=2 * FACADE_UPPER)
    if log is not None:
        log.update(exterior=exterior, upper=share, tall=tall)
    if exterior < .8 or min(share, tall) < FACADE_SHARE:
        return None
    ends, joined = [], 0
    for tip, sign in ((a, -1.), (b, 1.)):
        best, near = tip, BRIDGE_REACH
        for e in front:
            v = e[1] - e[0]
            if np.linalg.norm(v) < 1e-6 or abs(v @ axis) < np.cos(np.radians(12)) * np.linalg.norm(v):
                continue
            for k in range(2):
                # Sivun suuntainen julkisivuviiva jatkuu sillan päästä poispäin enintään BRIDGE_REACH päästä.
                gap = (e[k] - tip) @ axis * sign
                if (-.3 <= gap < near and abs((e[k] - start) @ normal) <= .35
                        and (e[1 - k] - e[k]) @ axis * sign > .1):
                    best, near = e[k], max(gap, 0.)
        joined += best is not tip
        ends.append(np.asarray(best, float))
    if log is not None:
        log.update(joined=joined)
    # Irrallinen silta ei yhdistä julkisivua: vähintään toisen pään on liityttävä julkisivuviivaan.
    if not joined or np.linalg.norm(ends[1] - ends[0]) > OPENING_WIDTH or upper_cover(ends[0], ends[1], upper) < FACADE_SHARE:
        return None
    # Erkkerin tai ulokkeen alle ei siltaa: sillan päässä ei ole pieltä, ja sillan tason läpi näkyy syvemmälle.
    # Ilman näyttöä kumpaankaan suuntaan (harva tai peitetty) silta tehdään kuten ennen pieliehtoa.
    jambs = ground_jambs(ends, start, axis, side_length, upper, out)
    if log is not None:
        log.update(jambs=jambs)
    if "auki" in jambs:
        return None
    return np.array(ends)


def side_exterior(p, q, start, axis, outside):
    """Osuus viivan p-q projektiosta kartan sivulle, jonka takana (0,5 m ulospäin) ei ole rakennusta.
    Rakennusten yhteisen sivun takana on toinen rakennus: osuus on pieni."""
    normal = np.array([-axis[1], axis[0]])
    out = -normal if ((p + q) * .5 - start) @ normal > 0 else normal
    feet = start + (((np.linspace(0, 1, 8)[:, None] * (q - p) + p) - start) @ axis)[:, None] * axis
    return float(np.mean(outside(feet + .5 * out)))


def sparse_facade(p, q, start, axis, upper, outside, log=None):
    """Harva mutta korkea julkisivu ulkosivun takana (esim. korkea julkisivu harvassa keilauksessa): yläjulkisivun pisteitä viivan kohdalla
    vähintään 80 % pituudesta ja sivun takana ei ole toista rakennusta."""
    if upper is None or outside is None:
        return False
    exterior = side_exterior(p, q, start, axis, outside)
    own = upper_cover(p, q, upper, width=.12)
    if log is not None:
        log.update(exterior=exterior, own=own)
    return exterior >= .8 and own >= .8


def continues_facade(p, q, front, log=None):
    """Viiva jatkaa näkyvää julkisivuviivaa samalla suoralla (esim. maantason julkisivu erkkerin alla,
    lähin kartan sivu on erkkerin vino sivu). Piilotettuna julkisivuun jäisi aukko."""
    length = np.linalg.norm(q - p)
    d = (q - p) / length
    for a, b in front:
        span = np.linalg.norm(b - a)
        if span < 1e-6:
            continue
        u = (b - a) / span
        if abs(u @ d) < np.cos(np.radians(CONTINUE_ANGLE)):
            continue
        normal = np.array([-u[1], u[0]])
        if max(abs((p - a) @ normal), abs((q - a) @ normal)) > CONTINUE_OFFSET:
            continue
        t = sorted([(p - a) @ u, (q - a) @ u])
        gap = max(t[0] - span, -t[1])
        if gap <= CONTINUE_GAP:
            if log is not None:
                log.update(continues=True)
            return True
    return False


def alongside_cut(a, b, lines, free=(True, True)):
    """Päätellyn viivan a-b vapaa pää (free: kumpikin pää erikseen), jonka rinnalla kulkee mitattu viiva (lines:
    [[p, q], ...]; samansuuntainen, 0,12 m-DOUBLE_BAND sivussa, alkaa enintään 0,3 m viivan päästä) pidemmälti kuin
    sivuetäisyys: viiva lyhennetään rinnakkaisen osuuden verran ja uusi pää liitetään porrasviivalla mitatun viivan
    päähän. Kokonaan rinnalla kulkevaa viivaa ei lyhennetä. Palauttaa [lyhennetty, porras...] tai None."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = np.linalg.norm(b - a)
    if length < 1e-6:
        return None
    u = (b - a) / length
    n = np.array([-u[1], u[0]])
    lo, hi, steps = 0., length, [None, None]
    for e in lines:
        e = np.asarray(e, float)
        span = np.linalg.norm(e[1] - e[0])
        if span < 1e-6 or abs((e[1] - e[0]) @ u) < np.cos(np.radians(10)) * span:
            continue
        side = (e - a) @ n
        if side[0] * side[1] <= 0 or abs(side).min() < .12 or abs(side).max() > DOUBLE_BAND:
            continue
        t = (e - a) @ u
        k, m = np.argmax(t), np.argmin(t)
        if free[0] and t[m] <= .3 and 0 < t[k] < length and t[k] > abs(side[k]) and t[k] > lo:
            lo, steps[0] = t[k], e[k]
        elif free[1] and t[k] >= length - .3 and 0 < t[m] < length and length - t[m] > abs(side[m]) and t[m] < hi:
            hi, steps[1] = t[m], e[m]
    if (steps[0] is None and steps[1] is None) or hi - lo < .3:
        return None
    p, q = a + lo * u, a + hi * u
    return [np.array([p, q])] + [np.array([x, y]) for x, y in ((p, steps[0]), (q, steps[1])) if y is not None]


def keep_uncovered(segments, hidden, opening_changes, edges, fronts=None, min_length=0., behind=(), max_depth=np.inf, log=None,
                   dense=None, upper=None, outside=None):
    """Kartan sivun suuntainen viiva piilotetaan vain, jos sen edessä on näkyvä viiva tai suljettu aukko.

    Muuten julkisivuun jäisi aukko. edges: kartan sivut (alut, suunnat, pituudet), myös rakennusten
    yhteiset sivut, joilla porttikäytävän seinä kulkee. Viiva korvataan ulkopinnan viivalla (fronts),
    jos sellainen on, tai se palautetaan näkyviin. behind: viivat, jotka säilytystilakin piilottaa
    ilman korvaajaa. max_depth: kartan sivun suuntaan sovitettu viiva (mapSeed) on julkisivu vain
    tätä lähempänä sivua tai jos dense(a, b) näkee sen kohdalla tiheän maantason seinän; muuten se on
    sisäpihan tai ulokkeen alle osunut harva sovite.
    log: valinnainen lista päätöksistä. upper (pisteet, korkeudet, hakemisto) ja outside(xy) mahdollistavat
    sillan kartan ulkosivulle (facade_bridge) ja harvan korkean julkisivun palautuksen (sparse_facade).
    Palauttaa (palautetut, korvatut, päätellyt viivat [[a, b], ...]: sillat sekä lyhennetyt viivat porrasviivoineen)."""
    fronts = fronts or {}
    starts, axes, lengths = (np.asarray(x, float) for x in edges)
    jambs = {i for _, members in opening_changes for i in members}
    front = [np.array([s.p0[:2], s.p1[:2]]) for i, s in enumerate(segments)
             if i not in hidden and i not in jambs and "kaari" not in s.info]
    front += [np.array([line.p0[:2], line.p1[:2]]) for line, _ in opening_changes]
    rows = []
    for i in hidden:
        s = segments[i]
        if "kaari" in s.info or s.length < 1e-6:
            continue
        p, q = np.asarray(s.p0[:2]), np.asarray(s.p1[:2])
        d = (q - p) / np.linalg.norm(q - p)
        c = (p + q) * .5
        t = np.clip(np.einsum("ij,ij->i", c - starts, axes), 0, lengths)
        foot = starts + t[:, None] * axes
        dist = np.linalg.norm(c - foot, axis=1)
        # Lähin samansuuntainen sivu: nurkassa lähin sivu voi olla poikittainen.
        dist[abs(axes @ d) < np.cos(np.radians(15))] = np.inf
        j = np.argmin(dist)
        if dist[j] > 1.2:
            continue
        n = np.array([-d[1], d[0]])
        if (foot[j] - c) @ n < 0:
            n = -n
        rows.append((float((foot[j] - c) @ n), i, p, d, float(s.length), n, j))
    restored, moved, bridges = [], [], []
    # Ulommasta alkaen: palautettu ulompi viiva voi peittää takana olevan rinnakkaisen.
    for depth, i, p, d, length, n, j in sorted(rows, key=lambda r: r[0]):
        k = max(4, int(length / .05))
        samples = p + ((np.arange(k) + .5) / k * length)[:, None] * d
        c = p + d * length * .5

        def covered(lines):
            cover = np.zeros(k, bool)
            for a, b in lines:
                span = np.linalg.norm(b - a)
                if span < 1e-6:
                    continue
                u = (b - a) / span
                if abs(u @ d) < np.cos(np.radians(12)):
                    continue
                offset = ((a + b) * .5 - c) @ n
                if offset < -.3 or offset > depth + COVER_BAND:
                    continue
                along = (samples - a) @ u
                cover |= (along >= -.05) & (along <= span + .05)
            return cover.mean()

        cover = covered(front)
        decision = "piilo"
        extra = {}
        seed = bool(segments[i].info.get("mapSeed"))
        if i in behind:
            decision = "säilytyskin piilottaa"
        elif cover < COVER_SHARE:
            a, b = (np.asarray(x[:2]) for x in fronts[i]) if i in fronts else (None, None)
            replaced = a is not None and np.linalg.norm(b - a) >= min_length and covered([np.array([a, b])]) >= COVER_SHARE
            bridge = None
            if not replaced and upper is not None and outside is not None and depth >= FACADE_DEPTH:
                bridge = facade_bridge(p, p + d * length, starts[j], axes[j], lengths[j], upper, outside, front, extra)
            if replaced:
                moved.append(i)
                front.append(np.array([a, b]))
                decision = "korvattu"
            elif bridge is not None and covered([bridge]) >= COVER_SHARE:
                bridges.append((i, bridge))
                front.append(bridge)
                decision = "silta"
            # Sillan tason läpi näkyi maantason seinä (erkkerin tai ulokkeen alla): viiva on julkisivu.
            elif (depth <= max_depth or not seed or "auki" in (extra.get("jambs") or ())
                  or (dense is not None and dense(p, p + d * length))
                  or sparse_facade(p, p + d * length, starts[j], axes[j], upper, outside, extra)
                  or continues_facade(p, p + d * length, front, extra)):
                restored.append(i)
                front.append(np.array([p, p + d * length]))
                decision = "palautettu"
            else:
                decision = "syvällä"
        if log is not None:
            log.append(dict(index=i, depth=depth, cover=cover, edge=int(j), edgeLength=float(lengths[j]), decision=decision, **extra))
    reasons = dict(hidden)
    for i in restored:
        del hidden[i]
    # Palautetun viivan pieli: piilotettu viiva, jonka toinen pää liittyy palautettuun ja toinen
    # näkyvään viivaan. Muuten syvennyksen takaseinä jäisi irti julkisivusta.
    ends = {i: np.array([s.p0[:2], s.p1[:2]]) for i, s in enumerate(segments) if "kaari" not in s.info}
    visible = [ends[i] for i in ends if i not in hidden and i not in jambs] + front
    linked = [ends[i] for i in restored]
    for _ in range(3):
        added = []
        for i in list(hidden):
            if i not in ends or not linked:
                continue
            tips = ends[i]
            near = [min(np.linalg.norm(np.asarray(e) - tip, axis=1).min() for e in group) <= .25 for group in (linked, visible) for tip in tips]
            # near: [linkitetty p0, linkitetty p1, näkyvä p0, näkyvä p1]
            if (near[0] and near[3]) or (near[1] and near[2]):
                added.append(i)
        if not added:
            break
        for i in added:
            del hidden[i]
            restored.append(i)
            linked.append(ends[i])
            visible.append(ends[i])
        if log is not None:
            log.extend(dict(index=i, depth=0., cover=0., edge=-1, edgeLength=0., decision="pieli") for i in added)
    # Sillan taakse jäävän syvennyksen pielet: lyhyt poikittainen viiva takaseinän päästä siltaan.
    for i, (a, b) in bridges:
        width = np.linalg.norm(b - a)
        u = (b - a) / width
        back = ends[i]
        for k, e in ends.items():
            if k in hidden or k in jambs or np.linalg.norm(e[1] - e[0]) > 1.6:
                continue
            v = (e[1] - e[0]) / max(np.linalg.norm(e[1] - e[0]), 1e-9)
            if abs(v @ u) > np.cos(np.radians(45)):
                continue
            for tip, other in ((e[0], e[1]), (e[1], e[0])):
                t = (other - a) @ u
                if (np.linalg.norm(back - tip, axis=1).min() <= .3 and -.3 <= t <= width + .3
                        and abs((other - a) @ [-u[1], u[0]]) <= .3):
                    hidden[k] = "bridgeJamb"
                    if log is not None:
                        log.append(dict(index=k, depth=0., cover=0., edge=-1, edgeLength=0., decision="sillan pieli"))
                    break
    # Päätellyn viivan (silta tai palautettu pisteetön viiva) vapaa pää ei kulje mitatun julkisivuviivan rinnalla:
    # rinnakkainen osuus lyhennetään pois ja uusi pää liitetään porrasviivalla mitatun viivan päähän (tarkastus71
    # P2, P3). Vapaa pää: sen lähellä (0,25 m) ei ole muun näkyvän viivan päätä.
    measured = [ends[i] for i in ends if i not in hidden and i not in jambs
                and len(segments[i].points) and not segments[i].info.get("silta")]
    measured += [np.array([line.p0[:2], line.p1[:2]]) for line, _ in opening_changes
                 if len(line.points) and not line.info.get("silta")]
    shown = [ends[i] for i in ends if i not in hidden and i not in jambs]
    shown += [np.array([line.p0[:2], line.p1[:2]]) for line, _ in opening_changes] + [np.asarray(x) for _, x in bridges]
    tips = np.array([e for line in shown for e in line]).reshape(-1, 2)

    def free(line):
        # Oma pää on itse tips-joukossa: vapaa, jos lähellä on vain se.
        return tuple(int(np.count_nonzero(np.linalg.norm(tips - tip, axis=1) <= .25)) <= 1 for tip in line)

    out = []
    for i, (a, b) in bridges:
        cut = alongside_cut(a, b, measured, free(np.array([a, b])))
        out.extend(cut or [np.array([a, b])])
        if cut and log is not None:
            log.append(dict(index=i, depth=0., cover=0., edge=-1, edgeLength=0., decision="silta lyhennetty"))
    for i in list(restored):
        s = segments[i]
        if i not in ends or len(s.points) and not s.info.get("silta"):
            continue
        cut = alongside_cut(*ends[i], measured, free(ends[i]))
        if cut:
            restored.remove(i)
            hidden[i] = reasons[i]
            out.extend(cut)
            if log is not None:
                log.append(dict(index=i, depth=0., cover=0., edge=-1, edgeLength=0., decision="lyhennetty"))
    return restored, moved, out


def plane_fill(a, b, upper, tol=PLANE_TOL, top=12.):
    """Pinnan täyttö suoralla a-b: osuus 0,2 m × 0,4 m -soluista (pituus × korkeus 0,3-12 m), joissa on piste enintään
    tol päässä suorasta. Seinä mitataan alhaalta ylös: jokainen korkeus painaa yhtä paljon, joten koko korkeudelta ja
    pituudelta toistuva pinta (julkisivu) voittaa matalan tai katkonaisen (kasvillisuus, erkkerin etupinta, aita)."""
    pts, heights, index = upper
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = np.linalg.norm(b - a)
    if length < 1e-6 or index is None:
        return 0.
    u = (b - a) / length
    ids = index.box(np.minimum(a, b) - tol - .05, np.maximum(a, b) + tol + .05)
    rel = pts[ids, :2] - a
    t, s, h = rel @ u, rel @ [-u[1], u[0]], heights[ids]
    use = (t >= 0) & (t < length) & (abs(s) <= tol - 1e-9) & (h >= .3) & (h < top)
    cells = max(1, int(np.ceil(length / .2)))
    rows = int(np.ceil((top - .3) / .4 - 1e-9))
    occupied = np.zeros((cells, rows), bool)
    occupied[np.minimum(cells - 1, (t[use] / .2).astype(int)), np.minimum(rows - 1, ((h[use] - .3) / .4).astype(int))] = True
    return float(occupied.mean())


def plane_scan(a, d, n, lo, hi, upper):
    """Sivun (alku a, suunta d, normaali n) suuntaiset tasot väliltä lo..hi: offset -PLANE_BAND..PLANE_BAND
    PLANE_TOL / 2 välein ja kallistus enintään 1°. Palauttaa (täyttö, offset keskikohdassa, kallistus) suurimmalle
    täytölle (sama solujako kuin plane_fill, laskettu kerralla)."""
    pts, heights, index = upper
    mid = (lo + hi) / 2
    if index is None or hi - lo < 1e-6:
        return 0., 0., 0.
    p, q = a + lo * d, a + hi * d
    ids = index.box(np.minimum(p, q) - PLANE_BAND - .2, np.maximum(p, q) + PLANE_BAND + .2)
    rel = pts[ids, :2] - a
    t, z, h = rel @ d, rel @ n, heights[ids]
    use = (t >= lo) & (t < hi) & (h >= .3) & (h < 12.)
    t, z, h = t[use], z[use], h[use]
    cells = max(1, int(np.ceil((hi - lo) / .2)))
    key = np.minimum(cells - 1, ((t - lo) / .2).astype(int)) * 30 + np.minimum(29, ((h - .3) / .4).astype(int))
    best = (-1., 0., 0.)
    offsets = np.arange(-PLANE_BAND, PLANE_BAND + 1e-9, PLANE_TOL / 2)
    for slope in np.tan(np.radians([0., -.5, .5, -1., 1.])):   # tasapelissä suorin
        level = z - slope * (t - mid)
        fills = np.array([np.count_nonzero(np.bincount(key[abs(level - z0) <= PLANE_TOL - 1e-9], minlength=cells * 30))
                          for z0 in offsets]) / (cells * 30)
        k = int(np.argmax(fills))
        if fills[k] > best[0]:
            # Yhtä täysien offsetien keskikohta (pinta on tasan PLANE_TOL-kaistan keskellä).
            run = k
            while run + 1 < len(fills) and fills[run + 1] >= fills[k] - 1e-12:
                run += 1
            best = (float(fills[k]), float((offsets[k] + offsets[run]) / 2), float(slope))
    return best


def visible_items(segments, hidden, opening_changes, moved, fronts):
    """Näkyvät suorat viivat: (laji, tunniste, päät, mitattu). Laji "s" = segments[i], "c" = opening_changes[k],
    "f" = fronts[i] (piilotetun viivan korvaava ulkopinta)."""
    jambs = {i for _, members in opening_changes for i in members}
    items = [("s", i, np.array([s.p0[:2], s.p1[:2]], float), bool(len(s.points)) and not s.info.get("silta"))
             for i, s in enumerate(segments) if i not in hidden and i not in jambs and "kaari" not in s.info]
    items += [("c", k, np.array([line.p0[:2], line.p1[:2]], float), bool(len(line.points)) and not line.info.get("silta"))
              for k, (line, _) in enumerate(opening_changes)]
    items += [("f", i, np.array([np.asarray(fronts[i][0])[:2], np.asarray(fronts[i][1])[:2]], float), True) for i in moved]
    return items


def hide_items(chosen, items, hidden, opening_changes, moved, reason, log=None, notes=None):
    """Piilota valitut näkyvät viivat (visible_items-indeksit). Aukon ylityksen jäsenet piilotetaan sen mukana."""
    drop = set()
    for m in chosen:
        kind, key = items[m][:2]
        if kind == "s":
            hidden[key] = reason
            rows = [key]
        elif kind == "c":
            drop.add(key)
            rows = list(opening_changes[key][1])
            for i in rows:
                hidden[i] = reason
        else:
            moved.remove(key)
            rows = []
        if log is not None:
            log.extend(dict(index=int(i), depth=0., cover=0., edge=-1, edgeLength=0., decision=reason, **(notes or {}).get(m, {}))
                       for i in rows)
    opening_changes[:] = [c for k, c in enumerate(opening_changes) if k not in drop]


def one_plane(segments, hidden, opening_changes, moved, fronts, outline, upper, restored=(), log=None):
    """Yksi taso julkisivua kohti. Kun saman kartan ulkosivun (vähintään PLANE_SIDE) suuntaisia viivoja on kahdessa
    rinnakkaisessa tasossa (erkkerit, sisennykset, kasvillisuus julkisivun edessä), linja kulkee tasossa, jossa pinta
    toistuu säännöllisimmin koko korkeudelta ja pituudelta (plane_fill): viivojen tasot sekä sivun suuntaiset tasot koko
    kaistalla (vahvin pinta voi olla tasossa, jossa ei ole viivaa). Pisteet päättävät: täytön on oltava vähintään
    PLANE_RATIO kertaa toisen tason täyttö, muuten viivoihin ei kosketa. Toisen tason viiva piilotetaan, kun valittu
    taso on myös sen kohdalla vähintään PLANE_RATIO kertaa vahvempi; pitkä (PLANE_KEEP) ja vahva (PLANE_STRONG)
    toinen taso on oikea porrastus ja jää, samoin keep_uncovered:n julkisivuksi palauttama mitattu viiva (restored). Tasojen väliset lyhyet poikkiviivat poistuvat. Valitun tason aukot, joiden kohdalla
    piilotettiin viiva, suljetaan päätellyllä sillalla. Kartan oma porrastus on eri sivu: sitä ei kosketa.
    Muuttaa hidden, opening_changes ja moved; palauttaa siltojen päät [(p, q), ...]."""
    (starts, axes, normals, lengths), _ = outline
    items = visible_items(segments, hidden, opening_changes, moved, fronts)
    if not items:
        return []
    ends = np.array([it[2] for it in items])
    size = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    dirs = (ends[:, 1] - ends[:, 0]) / np.maximum(size[:, None], 1e-9)
    mids = ends.mean(1)
    members = {}
    for m in range(len(items)):
        if size[m] < .3:
            continue
        rel = mids[m] - starts
        t = np.clip(np.einsum("ij,ij->i", rel, axes), 0, lengths)
        dist = np.linalg.norm(rel - t[:, None] * axes, axis=1)
        dist[abs(axes @ dirs[m]) < np.cos(np.radians(15))] = np.inf
        j = int(np.argmin(dist))
        if dist[j] > PLANE_BAND or lengths[j] < PLANE_SIDE:
            continue
        te, ze = (ends[m] - starts[j]) @ axes[j], (ends[m] - starts[j]) @ normals[j]
        # Viiva kuuluu sivulle, kun vähintään puolet siitä on sivun kohdalla (kartan porrastuksen kohdalla viiva voi
        # jatkua sivun ohi).
        if min(te.max(), lengths[j]) - max(te.min(), 0.) < .5 * abs(te[1] - te[0]) or abs(ze).max() > PLANE_BAND:
            continue
        members.setdefault(j, []).append((m, np.sort(te), float(ze.mean()), te, ze))
    hide, notes, bridges = set(), {}, []
    for j, rows in members.items():
        rows.sort(key=lambda r: r[2])
        levels = [[rows[0]]]
        for r in rows[1:]:
            group = levels[-1]
            centre = sum(size[g[0]] * g[2] for g in group) / sum(size[g[0]] for g in group)
            if r[2] - centre > PLANE_GAP:
                levels.append([r])
            else:
                group.append(r)
        measured = [sum(size[g[0]] for g in group if items[g[0]][3]) >= 1. for group in levels]
        if sum(measured) < 2:
            continue
        a, d, n = starts[j], axes[j], normals[j]
        lo = max(0., min(r[1][0] for r in rows))
        hi = min(lengths[j], max(r[1][1] for r in rows))
        if hi - lo < .3:
            continue

        def offset(group):
            # Tason etäisyys sivusta pituuden funktiona; vino tai lyhyt taso tasaisena.
            t = np.concatenate([g[3] for g in group])
            z = np.concatenate([g[4] for g in group])
            w = np.repeat([size[g[0]] for g in group], 2)
            if np.ptp(t) >= 3.:
                slope, base = np.polyfit(t, z, 1, w=np.sqrt(w))
                if abs(slope) <= np.tan(np.radians(5)):
                    return lambda x: base + slope * x
            mean = float(np.average(z, weights=w))
            return lambda x: mean + 0. * x

        planes = [offset(group) for group in levels]
        at = lambda k, t: a + t * d + planes[k](t) * n
        fills = [plane_fill(at(k, lo), at(k, hi), upper) for k in range(len(levels))]
        # Vahvin pinta voi olla tasossa, jossa ei ole viivaa (esim. yläjulkisivu, jonka edessä maantasossa on
        # kasvillisuutta ja takana ikkunasyvennyksiä): haetaan sivun suuntaiset tasot koko kaistalta.
        mid = (lo + hi) / 2
        best = plane_scan(a, d, n, lo, hi, upper)
        best = (plane_fill(a + lo * d + (best[1] + best[2] * (lo - mid)) * n, a + hi * d + (best[1] + best[2] * (hi - mid)) * n,
                           upper), best[1], best[2])
        # Viivaton taso, ellei jonkin viivojen tason pinta ole jo samassa tasossa (PLANE_TOL).
        if best[0] > max(fills) and all(abs(planes[k](mid) - best[1]) > PLANE_TOL for k in range(len(levels))):
            levels.append([])
            planes.append(lambda x, z0=best[1], s=best[2]: z0 + s * (x - mid))
            fills.append(best[0])
        order = np.argsort(fills)[::-1]
        win = int(order[0])
        by_points = fills[win] >= PLANE_RATIO * fills[order[1]]
        if PLANE_LOG is not None:
            PLANE_LOG.append(dict(side=[a.tolist(), (a + lengths[j] * d).tolist()], span=[lo, hi], win=win, fills=fills,
                                  offsets=[float(p((lo + hi) / 2)) for p in planes],
                                  members=[[(items[g[0]][0], int(items[g[0]][1]), bool(items[g[0]][3]), float(size[g[0]])) for g in group] for group in levels]))
        # Pisteet päättävät. Kun ne eivät erota tasoja selvästi, viivoihin ei kosketa (kartta ei yksin riitä:
        # kokeiltu, ja se kääntäisi pitkiä mitattuja viivoja liikejulkisivun tasoon).
        if not by_points:
            continue
        lost = []
        for k, group in enumerate(levels):
            if k == win:
                continue
            for m, ts, z, *_ in group:
                ta, tb = max(ts[0], 0.), min(ts[1], lengths[j])
                # keep_uncovered palautti viivan julkisivuksi (maantason seinä erkkerin tai ulokkeen alla, pieliehto).
                # Päätellyn (pisteettömän) palautetun viivan tehtävän hoitaa valitun tason silta.
                if tb - ta < .1 or (items[m][0] == "s" and items[m][1] in restored and items[m][3]):
                    continue
                own = plane_fill(*ends[m], upper)
                there = plane_fill(at(win, ta), at(win, tb), upper)
                if there < PLANE_RATIO * own or there <= 0:
                    continue
                if size[m] >= PLANE_KEEP and own >= PLANE_STRONG * there:
                    continue
                # Valitun tason takana oleva pitkä maantason seinä (maantason julkisivu ylempien kerrosten alla,
                # käyttäjän päätös 30.11.) jää, kun se on maantasossa yhtä vahva kuin valittu taso.
                # Vain yhtenäinen mitattu viiva (ei aukkojen yli yhdistetty eikä päätelty).
                single = items[m][3] and (items[m][0] != "c" or "mapOpening" not in opening_changes[items[m][1]][0].info)
                if (single and size[m] >= PLANE_KEEP and z > planes[win]((ta + tb) / 2)
                        and plane_fill(*ends[m], upper, top=PLANE_LOW) >= PLANE_STRONG * plane_fill(at(win, ta), at(win, tb), upper, top=PLANE_LOW)):
                    continue
                hide.add(m)
                lost.append(ts)
                notes[m] = dict(plane=float(planes[win]((ta + tb) / 2)), own=own, there=there, side=int(j), sideEnds=[a.tolist(), (a + lengths[j] * d).tolist()])
        if not lost:
            continue
        # Tasojen väliset lyhyet poikkiviivat: toinen pää piilotetun viivan päässä.
        tips = np.array([ends[m][k] for m in hide for k in (0, 1)])
        for m in range(len(items)):
            if m in hide or size[m] > PLANE_BAND + .3 or abs(dirs[m] @ d) > np.cos(np.radians(30)):
                continue
            te, ze = (ends[m] - a) @ d, (ends[m] - a) @ n
            if te.min() < -.3 or te.max() > lengths[j] + .3 or abs(ze).max() > PLANE_BAND + .1:
                continue
            if np.linalg.norm(tips[:, None] - ends[m][None], axis=2).min() <= .25:
                hide.add(m)
                notes[m] = dict(step=True, side=int(j))
        # Valittu taso jatkuu piilotettujen viivojen matkalla: sen viivojen väliin ja ohi tulee päätelty silta.
        # Sillan pää liitetään valitun tason viivan päähän tai muun näkyvän viivan päähän (PLANE_GAP * 2).
        cover = []
        for ta, tb in sorted((max(s[0], 0.), min(s[1], lengths[j])) for s in lost):
            if cover and ta - cover[-1][1] <= PLANE_JOIN:
                cover[-1][1] = max(cover[-1][1], tb)
            else:
                cover.append([ta, tb])
        kept = [(r[1], r[0]) for r in levels[win] if r[0] not in hide]  # tyhjä, kun voittaja on viivaton taso
        shown = [m for m in range(len(items)) if m not in hide]
        # Silta jatkuu seuraavan näkyvän viivan päähän (enintään OPENING_WIDTH), kun välissä ei ole viivaa ja valittu
        # taso jatkuu välin yli (täyttö vähintään PLANE_STRONG kertaa sivun täyttö): julkisivuun ei jää rakoa.
        span = [(np.sort((ends[m] - a) @ d), m) for m in shown]
        # Väliin osuvat ja viereiset valitun tason viivat kuuluvat samaan linjaan (PLANE_JOIN).
        for ts, _ in sorted(kept, key=lambda r: r[0][0]):
            for c in cover:
                if ts[1] >= c[0] - PLANE_JOIN and ts[0] <= c[1] + PLANE_JOIN:
                    c[0], c[1] = min(c[0], max(ts[0], 0.)), max(c[1], min(ts[1], lengths[j]))
        for c in cover:
            for side in (0, 1):
                edge = c[side]
                if side:
                    ahead = [(ts[0], m) for ts, m in span if edge + .05 < ts[0] <= edge + OPENING_WIDTH]
                else:
                    ahead = [(ts[1], m) for ts, m in span if edge - OPENING_WIDTH <= ts[1] < edge - .05]
                ahead = [(t, m) for t, m in ahead if abs((ends[m] - a) @ n).min() <= PLANE_BAND]
                if not ahead:
                    continue
                t, m = min(ahead, key=lambda r: abs(r[0] - edge))
                g0, g1 = sorted((edge, t))
                between = any(ts[1] > g0 + .05 and ts[0] < g1 - .05 and abs((ends[k] - a) @ n).min() <= PLANE_BAND
                              for ts, k in span if k != m)
                if not between and plane_fill(at(win, g0), at(win, g1), upper) >= PLANE_STRONG * fills[win]:
                    c[side] = t
        for c0, c1 in cover:
            cuts = [(c0, None, c0, None)]
            for ts, m in sorted(kept, key=lambda r: r[0][0]):
                if ts[1] > c0 - .05 and ts[0] < c1 + .05:
                    cuts.append((ts[0], m, ts[1], m))
            cuts.append((c1, None, c1, None))
            for (_, _, ta, ma), (tb, mb, _, _) in zip(cuts, cuts[1:]):
                if tb - ta <= .05:
                    continue
                tips = []
                for t, m, far in ((ta, ma, False), (tb, mb, True)):
                    if m is not None:
                        tip = ends[m][np.argmin((ends[m] - a) @ d) if far else np.argmax((ends[m] - a) @ d)]
                    else:
                        tip = at(win, t)
                        near = [e for k in shown for e in ends[k] if np.linalg.norm(e - tip) <= 2 * PLANE_GAP]
                        if near:
                            e = min(near, key=lambda e: np.linalg.norm(e - tip))
                            # Samassa tasossa (PLANE_TOL) oleva pää: silta siihen. Muuten silta pysyy tasossa ja
                            # päähän tulee lyhyt poikkiviiva (ei vinoa siltaa toisen tason päähän).
                            if abs((e - a) @ n - planes[win]((e - a) @ d)) <= PLANE_TOL:
                                tip = e
                            elif np.linalg.norm(e - tip) > .05:
                                bridges.append((np.array(tip, float), np.array(e, float)))
                    tips.append(np.array(tip, float))
                if np.linalg.norm(tips[1] - tips[0]) > .05:
                    bridges.append(tuple(tips))
    hide_items(sorted(hide), items, hidden, opening_changes, moved, "otherPlane", log, notes)
    return bridges


def segment_cross(p, q, r, s, margin=.05):
    """Janat p-q ja r-s leikkaavat, ja leikkauspiste on yli margin kummankin janan päistä (X, ei T eikä L)."""
    u, v, w = q - p, s - r, r - p
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-12:
        return False
    t = (w[0] * v[1] - w[1] * v[0]) / den
    k = (w[0] * u[1] - w[1] * u[0]) / den
    lu, lv = np.linalg.norm(u), np.linalg.norm(v)
    return margin / lu < t < 1 - margin / lu and margin / lv < k < 1 - margin / lv


def point_segment(x, p, q):
    v = q - p
    t = np.clip(((x - p) @ v) / max(v @ v, 1e-12), 0, 1)
    return np.linalg.norm(x - p - t * v)


def stray_interior(segments, hidden, opening_changes, moved, fronts, outline, restored=(), log=None):
    """Sisäpuolen irralliset pätkät: STRAY_FREE * 2 - STRAY_LENGTH pitkä viiva kokonaan vähintään STRAY_DEPTH kartan
    sisällä, jonka edessä (kartan ulkosivun puolella) on mitattu julkisivuviiva ja joka risteää toisen näkyvän viivan kanssa
    tai jonka pää on vapaa (muuta näkyvää viivaa ei ole STRAY_FREE lähempänä). Ikkunasta näkyvä sisäseinä tai kalusto
    ei ole julkisivua. Liitokset, pielet ja syvennysten takaseinät liittyvät kummastakin päästään."""
    (starts, axes, normals, lengths), filled = outline
    items = visible_items(segments, hidden, opening_changes, moved, fronts)
    if not items:
        return
    ends = np.array([it[2] for it in items])
    size = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    dirs = (ends[:, 1] - ends[:, 0]) / np.maximum(size[:, None], 1e-9)
    measured = np.array([it[3] for it in items])

    def depth(x):
        rel = x - starts
        t = np.clip(np.einsum("ij,ij->i", rel, axes), 0, lengths)
        return np.linalg.norm(rel - t[:, None] * axes, axis=1)

    chosen, notes = [], {}
    # Lyhyt liitos (julkisivun porras) on alle 2 * STRAY_FREE: sen pää on aina "vapaa".
    for m in np.flatnonzero((size <= STRAY_LENGTH) & (size >= 2 * STRAY_FREE)):
        probe = np.array([ends[m][0], ends[m].mean(0), ends[m][1]])
        if not filled(probe).all():
            continue
        dist = [depth(x) for x in probe]
        # keep_uncovered palautti viivan ulkosivun julkisivuksi (esim. maantason seinä ulokkeen alla): ei pätkä.
        # Rakennusten yhteiselle sivulle palautettu viiva voi silti olla pätkä.
        if items[m][0] == "s" and items[m][1] in restored and dist[1].min() <= PLANE_BAND:
            continue
        if min(x.min() for x in dist) < STRAY_DEPTH:
            continue
        # Lähin ulkosivu ja sen suuntainen mitattu julkisivuviiva viivan edessä.
        j = int(np.argmin(dist[1]))
        a, d, n = starts[j], axes[j], normals[j]
        te, ze = (ends[m] - a) @ d, (ends[m] - a) @ n
        front = False
        for k in np.flatnonzero(measured & (size >= 1.) & (abs(dirs @ d) >= np.cos(np.radians(15)))):
            if k == m:
                continue
            tk, zk = (ends[k] - a) @ d, (ends[k] - a) @ n
            if (abs(zk).max() <= PLANE_BAND and zk.max() < ze.min() - .1
                    and tk.min() <= te.max() + .1 and tk.max() >= te.min() - .1):
                front = True
                break
        if not front:
            continue
        others = [k for k in range(len(items)) if k != m]
        cross = any(segment_cross(*ends[m], *ends[k]) for k in others)
        free = [min(point_segment(tip, *ends[k]) for k in others) > STRAY_FREE if others else True for tip in ends[m]]
        if cross or any(free):
            chosen.append(m)
            notes[m] = dict(cross=bool(cross), free=int(sum(free)))
    hide_items(chosen, items, hidden, opening_changes, moved, "strayInterior", log, notes)


WALL_INFO_KEYS = ("korkeus", "sokkeli", "sokkeli_yla", "pinta", "kohina", "kallistus")   # sp.wall_info


def crossing_point(p, q, r, s):
    """Janojen p-q ja r-s suorien leikkauspiste (None, jos yhdensuuntaiset)."""
    u, v, w = q - p, s - r, r - p
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-12:
        return None
    return p + (w[0] * v[1] - w[1] * v[0]) / den * u


def resolve_crossings(sp, segments, hidden, opening_changes, moved, fronts, outline=None, log=None, refit=None):
    """Seinät eivät mene ristiin: ne kohtaavat päistään. Kahden näkyvän viivan risteys (segment_cross) puretaan.
    Liitettyä päätä (toisen näkyvän viivan pää enintään CROSS_LINK päässä: kulma tai liitos) ei katkaista.
    - Viiva, jonka lyhyempi varsi on lyhyempi (yli menevä pää), katkaistaan risteykseen, kun varsi on enintään
      CROSS_TRIM: risti muuttuu T-liitokseksi.
    - Jos sen pää on liitetty: lähes samansuuntainen (alle CROSS_ANGLE) kartan suunnasta enemmän poikkeava vino
      kaksoisviiva (enintään STRAY_LENGTH, toisen vieressä 2 * STRAY_FREE vähintään COVER_SHARE matkaltaan)
      piilotetaan; muuten toisen viivan yli menevä pää katkaistaan (enintään CROSS_TRIM, ei liitetty) tai toinen
      viiva piilotetaan (enintään STRAY_LENGTH, kummastakin päästä vapaa).
    - Muuten lähes samansuuntainen enintään STRAY_LENGTH pitkä pätkä toisen viivan vieressä piilotetaan.
    - Muuten lähes samansuuntaisista limittäisistä paloista (pidemmät varret risteyksen eri puolilla) kartan sivun
      suunnasta enemmän poikkeava katkaistaan risteykseen.
    - Muuten enintään PLANE_KEEP pitkä, kummastakin päästä vapaa viiva, joka on keskimäärin vähintään PLANE_GAP
      kauempana kartan ulkosivuista kuin toinen, piilotetaan.
    - Muut risteykset jäävät.
    Katkaistava viiva korvataan (opening_changes) uudella viivalla; sen pisteet rajataan uudelle matkalle ja
    pintatiedot lasketaan uudelleen (refit), korvattu näkyy historiassa. Kaaria ja aukon ylityksiä, joissa on mitattuja
    paloja, ei katkaista."""
    skipped = set()

    def refresh(line):
        # Pintatiedot (korkeus, sokkeli, pinta, kohina, kallistus) uudelle matkalle; muut tiedot säilyvät.
        if refit is None or not len(line.points) or line.info.get("silta"):
            return
        keep = {k: v for k, v in line.info.items() if k not in WALL_INFO_KEYS}
        refit(line)
        line.info.update(keep)

    def skew(e):
        # Poikkeama lähimmän kartan sivun suunnasta tai sen normaalista, astetta.
        if outline is None:
            return 0.
        starts, axes, _, lengths = outline[0]
        rel = e.mean(0) - starts
        t = np.clip(np.einsum("ij,ij->i", rel, axes), 0, lengths)
        j = np.argmin(np.linalg.norm(rel - t[:, None] * axes, axis=1))
        u = (e[1] - e[0]) / max(np.linalg.norm(e[1] - e[0]), 1e-9)
        c = abs(u @ axes[j])
        return float(min(np.degrees(np.arccos(min(c, 1.))), np.degrees(np.arcsin(min(c, 1.)))))

    def off_map(e):
        # Keskimääräinen etäisyys lähimpään kartan ulkosivuun.
        if outline is None:
            return 0.
        starts, axes, _, lengths = outline[0]
        out = []
        for f in np.linspace(0, 1, 11):
            rel = e[0] + f * (e[1] - e[0]) - starts
            t = np.clip(np.einsum("ij,ij->i", rel, axes), 0, lengths)
            out.append(np.linalg.norm(rel - t[:, None] * axes, axis=1).min())
        return float(np.mean(out))

    def pair(a, b):
        return frozenset((tuple(np.round(ends[a].ravel(), 4)), tuple(np.round(ends[b].ravel(), 4))))
    for _ in range(500):
        items = visible_items(segments, hidden, opening_changes, moved, fronts)
        ends = [it[2] for it in items]
        size = np.array([np.linalg.norm(e[1] - e[0]) for e in ends])
        found = None
        E = np.array(ends).reshape(-1, 2, 2)
        lo, hi = E.min(1), E.max(1)
        near = np.all((lo[:, None] <= hi[None] + 1e-9) & (lo[None] <= hi[:, None] + 1e-9), axis=2)
        np.fill_diagonal(near, False)
        for m in np.argsort(size):
            for k in np.flatnonzero(near[m]):
                if pair(m, k) not in skipped and segment_cross(*ends[m], *ends[k]):
                    found = (int(m), int(k))
                    break
            if found:
                break
        if found is None:
            return
        m, k = found
        x = crossing_point(*ends[m], *ends[k])
        arm = [np.linalg.norm(ends[i] - x, axis=1) for i in (m, k)]
        u = [(ends[i][1] - ends[i][0]) / max(size[i], 1e-9) for i in (m, k)]
        angle = np.degrees(np.arccos(min(1., abs(u[0] @ u[1]))))
        pick = (m, k)

        def linked(i, p):
            # Pää on liitetty, kun jonkin muun näkyvän viivan (ei risteyksen toinen viiva) pää on CROSS_LINK lähempänä.
            return any(np.linalg.norm(ends[j] - p, axis=1).min() <= CROSS_LINK for j in range(len(items)) if j not in pick)
        cut = [ends[i][int(np.argmin(a))] for i, a in zip(pick, arm)]

        can_trim = [arm[z].min() <= CROSS_TRIM and not linked(pick[z], cut[z]) for z in (0, 1)]
        free_both = [not linked(i, ends[i][0]) and not linked(i, ends[i][1]) for i in pick]
        over = 0 if arm[0].min() <= arm[1].min() else 1
        vino = max((0, 1), key=lambda z: skew(ends[pick[z]]))
        short = 0 if size[m] <= size[k] else 1

        def along(z):
            # Viiva kulkee toisen vieressä (2 * STRAY_FREE) vähintään COVER_SHARE matkaltaan (vino kaksoisviiva).
            e, o = ends[pick[z]], ends[pick[1 - z]]
            return np.mean([point_segment(e[0] + f * (e[1] - e[0]), *o) <= 2 * STRAY_FREE for f in np.linspace(0, 1, 11)]) >= COVER_SHARE
        action = []
        if can_trim[over]:
            action = [("trim", pick[over], arm[over])]
        elif arm[over].min() <= CROSS_TRIM:
            # Yli menevä pää on liitetty (kulma tai liitos): sitä ei katkaista. Vino kaksoisviiva piilotetaan, muuten
            # kulman läpi menevän viivan yli menevä pää katkaistaan tai irrallinen pätkä piilotetaan.
            z = 1 - over
            if angle < CROSS_ANGLE and size[pick[vino]] <= STRAY_LENGTH and along(vino):
                action = [("hide", pick[vino])]
            elif can_trim[z]:
                action = [("trim", pick[z], arm[z])]
            elif size[pick[z]] <= STRAY_LENGTH and free_both[z]:
                action = [("hide", pick[z])]
        elif angle < CROSS_ANGLE and size[pick[short]] <= STRAY_LENGTH and along(short):
            # Lyhyt vino pätkä toisen viivan päällä.
            action = [("hide", pick[short])]
        elif angle < CROSS_ANGLE and (ends[m][np.argmax(arm[0])] - x) @ (ends[k][np.argmax(arm[1])] - x) < 0:
            # Saman julkisivun palat limittäin: kartan sivun suunnasta enemmän poikkeava (vino) pala katkaistaan
            # risteykseen, ellei sen katkaistava pää ole liitetty. Se liittyy toiseen, eikä kattavuus muutu.
            if not linked(pick[vino], cut[vino]):
                action = [("trim", pick[vino], arm[vino])]
        else:
            # Kaksi pitkää ristikkäistä viivaa: kartasta selvästi poikkeava (PLANE_GAP) ei ole seinä.
            fit = [off_map(ends[i]) for i in pick]
            worse = int(np.argmax(fit))
            if fit[worse] - fit[1 - worse] >= PLANE_GAP and size[pick[worse]] <= PLANE_KEEP and free_both[worse]:
                action = [("hide", pick[worse])]
        done = False
        for step in action:
            i = step[1]
            kind, key = items[i][:2]
            if step[0] == "hide":
                hide_items([i], items, hidden, opening_changes, moved, "crossing", log, {i: dict(angle=float(angle))})
                done = True
                break
            keep = ends[i][int(np.argmax(step[2]))]
            if kind == "s":
                seg = segments[key]
                start, stop = (keep, x) if np.argmax(step[2]) == 0 else (x, keep)
                along = (seg.points[:, :2] - start) @ seg.direction if len(seg.points) else np.empty(0)
                span = np.linalg.norm(stop - start)
                line = sp.Segment(np.array(start, float), np.array(stop, float), seg.direction, seg.offset,
                                  seg.points[(along >= -.03) & (along <= span + .03)] if len(seg.points) else seg.points,
                                  snapped=seg.snapped, info=dict(seg.info))
                refresh(line)
                opening_changes.append((line, [key]))
            elif kind == "c" and "mapPieces" not in opening_changes[key][0].info and (
                    not opening_changes[key][1] or "mapOpening" not in opening_changes[key][0].info):
                # Päätelty silta tai aiemmin katkaistu viiva: korvataan paikallaan.
                old, members = opening_changes[key]
                start, stop = (keep, x) if np.argmax(step[2]) == 0 else (x, keep)
                span = float(np.linalg.norm(stop - start))
                along = (old.points[:, :2] - start) @ old.direction if len(old.points) else np.empty(0)
                info = dict(old.info, mapOpening=[[0., span]]) if "mapOpening" in old.info else dict(old.info)
                line = sp.Segment(np.array(start, float), np.array(stop, float), old.direction, old.offset,
                                  old.points[(along >= -.03) & (along <= span + .03)] if len(old.points) else old.points,
                                  snapped=old.snapped, info=info)
                refresh(line)
                opening_changes[key] = (line, members)
            else:
                continue
            done = True
            if log is not None and kind == "s":
                log.append(dict(index=int(key), depth=0., cover=0., edge=-1, edgeLength=0., decision="crossingTrim", angle=float(angle)))
        if not done:
            skipped.add(pair(m, k))


def low_density(a, b, pts, heights, index):
    """Maantason (0,3-2,6 m) otospisteitä metriä kohden enintään 6 cm:n päässä viivasta."""
    length = np.linalg.norm(b - a)
    if length < 1e-6 or index is None:
        return 0.
    u = (b - a) / length
    ids = index.box(np.minimum(a, b) - .2, np.maximum(a, b) + .2)
    rel = pts[ids, :2] - a
    along, side = rel @ u, rel @ [-u[1], u[0]]
    return np.count_nonzero((along >= 0) & (along <= length) & (abs(side) <= .06) & (heights[ids] < 2.6)) / length


def dense_wall_test(segments, pts, heights, index):
    """Tiheä maantason seinä: vähintään puolet kohteen mitattujen yli 2 m:n viivojen mediaanitiheydestä.
    Otos on koko pilvestä, joten tiheys riippuu keilauksesta ja kohteesta."""
    dens = [low_density(np.asarray(s.p0[:2]), np.asarray(s.p1[:2]), pts, heights, index) for s in segments
            if s.length >= 2 and len(s.points) and "kaari" not in s.info and not s.info.get("silta")]
    limit = DENSE_SHARE * float(np.median(dens)) if dens else np.inf
    return lambda a, b: low_density(a, b, pts, heights, index) >= limit


def join_openings(sp, segments, openings, protected, pts, heights, index, opt):
    """Koko aukko on päätelty. Säilytä alkuperäisten pielten mitatut ja päätellyt osuudet."""
    groups = []
    for left, a, right, b in openings:
        # Kierroksella 1 koottu viiva on jo korjausten oma kohde. Sen
        # päähän voidaan jatkaa vastakkaista pieliviivaa alkuperäisen ID:n säilyttämiseksi.
        members = {left, right} - protected
        gaps = [(a, b)]
        for i in range(len(groups) - 1, -1, -1):
            other, spans = groups[i]
            if members & other:
                members.update(other)
                gaps.extend(spans)
                del groups[i]
        groups.append((members, gaps))
    changes = []
    for members, gaps in groups:
        members = sorted(members)
        vertices = np.vstack([np.array(gaps).reshape(-1, 2)] +
                             [[segments[i].p0, segments[i].p1] for i in members])
        direction = segments[members[0]].direction if members else gaps[0][1] - gaps[0][0]
        order = np.argsort(vertices @ direction)
        a, b = vertices[order[[0, -1]]]
        axis = (b - a) / np.linalg.norm(b - a)
        normal = np.array([-axis[1], axis[0]])
        if abs((vertices - a) @ normal).max() > .055:
            # Peräkkäisissä aukoissa koko ketju voi kaareutua, vaikka yksittäiset
            # pielet ovat suoria. Yhdistä silloin vain itse aukkojen päät.
            for p, q in gaps:
                if np.linalg.norm(q-p) <= .05:
                    continue
                u = (q-p) / np.linalg.norm(q-p)
                bridge = sp.Segment(p, q, u, p @ [-u[1], u[0]], np.empty((0, 2)), snapped=True,
                                    info={"silta": True, "mapOpening": [[0., float(np.linalg.norm(q-p))]]})
                changes.append((bridge, []))
            continue
        points = np.vstack([segments[i].points for i in members]) if members else np.empty((0, 2))
        line = sp.Segment(a, b, axis, a @ normal, points, snapped=all(segments[i].snapped for i in members))
        if members:
            sp.wall_info([line], pts, heights, index, opt)
        else:
            line.info["silta"] = True
        line.info["mapOpening"] = [sorted([float((p-a) @ axis), float((q-a) @ axis)]) for p, q in gaps if np.linalg.norm(q-p) > .05]
        # Moottorin yleinen 50 cm katkoraja yhdistäisi pienenkin pisteettömän
        # aukon. Pidä tässä tarkat alkuperäiset mittausvälit ja aukkojen rajat.
        intervals = []
        for i in members:
            for p, q, measured, snapped in sp.measured_pieces([segments[i]]):
                lo, hi = sorted([(p-a) @ axis, (q-a) @ axis])
                if measured:
                    intervals.append((max(0., lo), min(line.length, hi), snapped))
        pieces = []
        def piece(lo, hi, measured, snapped):
            if hi - lo > 1e-6:
                pieces.append(dict(a=(a+lo*axis).tolist(), b=(a+hi*axis).tolist(),
                                   measured=bool(measured), snapped=bool(snapped)))
        pos = 0.
        for lo, hi, snapped in sorted(intervals):
            piece(pos, lo, False, line.snapped)
            piece(max(pos, lo), hi, True, snapped)
            pos = max(hi, pos)
        piece(pos, line.length, False, line.snapped)
        line.info["mapPieces"] = pieces
        changes.append((line, members))
    return changes


def near_map_cells(xy, cells, dist, fallback, chunk=1_000_000):
    """Moottorin 3 × 3 -naapurusto yhden tavun hakutauluna tiiviissä kaupunkikohteessa."""
    if not len(cells):
        return np.zeros(len(xy), bool)
    ij = np.floor(cells / dist).astype(np.int64)
    lo, hi = ij.min(0)-1, ij.max(0)+1
    width, height = (int(x) for x in hi-lo+1)
    if width * height > 16_000_000:
        return fallback(xy, cells, dist, chunk)
    grid = np.zeros((width, height), bool)
    x, y = (ij-lo).T
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            grid[x+dx,y+dy] = True
    out = np.empty(len(xy), bool)
    for i in range(0, len(xy), chunk):
        pts = xy[i:i+chunk]
        x = np.floor(pts[:,0] / dist).astype(np.int64) - lo[0]
        y = np.floor(pts[:,1] / dist).astype(np.int64) - lo[1]
        inside = (x>=0) & (y>=0) & (x<width) & (y<height)
        out[i:i+len(pts)] = inside & grid[x.clip(0,width-1), y.clip(0,height-1)]
    return out


def map_ground_indices(ground, xy):
    """Laske maanpintaruudun indeksit ilman suurten N × 2 -välitulosten varausta."""
    x = np.floor(xy[:, 0] / ground.cell).astype(np.int64)
    y = np.floor(xy[:, 1] / ground.cell).astype(np.int64)
    x -= ground.off[0]
    y -= ground.off[1]
    return x.clip(0, ground.shape[0]-1, out=x), y.clip(0, ground.shape[1]-1, out=y)


def map_height_band(xyz, height, lo, hi, chunk=1_000_000):
    """Korkeuskaista pisterivien alkuperäisessä järjestyksessä, vain yksi tulospilvi muistissa."""
    keep = np.empty(len(xyz), dtype=bool)
    for start in range(0, len(xyz), chunk):
        heights = height(xyz[start:start+chunk])
        keep[start:start+len(heights)] = (heights >= lo) & (heights < hi)
    return xyz[keep]


def extract_with_sample(sp, xyz, opt):
    """Karttasovitus käyttää samaa viiden miljoonan pisteen otosta kuin peruslaskenta."""
    sample = sp.ground_sample(xyz)
    original = sp.ground_sample
    near = sp._near_cells
    band, indices = sp._band, sp.Ground._idx
    def sampled(points, *args, **kwargs):
        if points is xyz and not args and not kwargs:
            return sample
        return original(points, *args, **kwargs)
    try:
        sp.ground_sample = sampled
        sp._band, sp.Ground._idx = map_height_band, map_ground_indices
        sp._near_cells = lambda xy, cells, dist: near_map_cells(xy, cells, dist, near)
        base = sp.extract_walls(xyz, opt)
    finally:
        sp.ground_sample = original
        sp._near_cells = near
        sp._band, sp.Ground._idx = band, indices
    return base, sample


def extract(sp, xyz, opt, guide, origin, alternatives=None):
    if opt.profile == "als" or opt.indoor:
        raise ValueError("Karttaohjaus tarvitsee maasta keilatun ulkojulkisivun.")
    base, sample = extract_with_sample(sp, xyz, opt)
    # Lue muistikuvaus kerran. Rivi kerrallaan tehtävä kahden sarakkeen
    # axis=0-reduktio on hitaampi ja toinen täysi läpikäynti kasvattaa levyliikennettä.
    lo, hi = np.full(2, np.inf), np.full(2, -np.inf)
    for start in range(0, len(xyz), 1_000_000):
        chunk = xyz[start:start+1_000_000]
        for k in range(2):
            lo[k] = min(lo[k], chunk[:,k].min())
            hi[k] = max(hi[k], chunk[:,k].max())
    return extract_from_base(sp, base, sample, lo, hi, opt, guide, origin, alternatives)


def straighten(sp, result, outline, edges, box, joined, candidates, pts, heights, index, opt, fronts, kept_hidden, upper=None):
    """Oletustila: suorista julkisivu aukkojen ohi ja poista lyhyet sisäviivat, mutta älä jätä julkisivuun aukkoa.

    fronts ja kept_hidden ovat säilytystilan (behind_facade) tulos samoille viiville. upper: pisteet,
    korkeudet ja hakemisto myös yläjulkisivulta (oletus pts, heights, index).
    Palauttaa (piilotetut, aukkojen ylitykset, korvaavat ulkopinnan viivat)."""
    (starts, axes, _, lengths), filled = outline
    # Säilytystilassakin piilotettu viiva ilman korvaajaa ei ole julkisivua.
    behind = {i for i in kept_hidden if i not in fronts}
    passage = lambda a, b, inward: passage_behind(a, b, inward, pts, heights, index)
    hidden, gaps, steps = straight_outline(result, outline, box, joined, candidates, passage)
    opening_changes = join_openings(sp, result, gaps, joined, pts, heights, index, opt) + bridge_steps(sp, steps)
    sides = (np.vstack([starts, *[e[0][None] for e in edges]]), np.vstack([axes, *[e[1][None] for e in edges]]),
             np.concatenate([lengths, [e[2] for e in edges]]))
    dense = dense_wall_test(result, pts, heights, index)
    upper = upper if upper is not None else (pts, heights, index)
    outside = lambda xy: ~filled(xy)
    restored, moved, bridges = keep_uncovered(result, hidden, opening_changes, sides, fronts, opt.min_length, behind, RESTORE_DEPTH,
                                       DECISIONS, dense, upper, outside)
    opening_changes += bridge_steps(sp, bridges)
    opening_changes += bridge_steps(sp, one_plane(result, hidden, opening_changes, moved, fronts, outline, upper, restored, DECISIONS))
    stray_interior(result, hidden, opening_changes, moved, fronts, outline, restored, DECISIONS)
    resolve_crossings(sp, result, hidden, opening_changes, moved, fronts, outline, DECISIONS,
                      lambda line: sp.wall_info([line], pts, heights, index, opt))
    return hidden, opening_changes, {i: fronts[i] for i in moved}


def extract_from_base(sp, base, sample, lo, hi, opt, guide, origin, alternatives=None):
    """Karttasovitus moottorin perustuloksesta. Erillään, jotta säännöt voi kokeilla tallennetun perustuloksen päällä."""
    origin = np.asarray(origin)
    box = np.reshape(guide["box"], (2, 2))-origin
    ground = sp.Ground(sample, opt.ground_cell)
    h = sample[:, 2]-ground.at(sample[:, :2])
    keep = (h >= .3) & (h < 6.)
    pts, heights = sample[keep], h[keep]
    edges = []
    seen = set()
    candidates = []
    lo = lo - 1.2
    hi = hi + 1.2
    if np.any(hi < box[0]) or np.any(lo > box[1]):
        raise ValueError("Rakennuskartan alue ei osu nykyiseen pilveen.")
    index = sp._GridIndex(pts[:, :2], 1.) if len(pts) else None
    for ring in guide["rings"]:
        vertices = np.asarray(ring)-origin
        for a, b in zip(vertices, np.roll(vertices, -1, axis=0)):
            if np.any(np.maximum(a, b) < lo) or np.any(np.minimum(a, b) > hi):
                continue
            length = np.linalg.norm(b-a)
            key = tuple(sorted((tuple(a), tuple(b))))
            if length < .25 or key in seen:
                continue
            seen.add(key)
            edges.append((a, (b-a)/length, length))
            if index is not None:
                candidates.extend(fit_edge(sp, pts, heights, index, a, b, opt))
    # Vahva, kahdesta päästä liittyvä seinä saa säilyä myös kartasta poikkeavana sisäänvetona.
    kept = []
    anchors = []
    for s in base:
        if neighbours(s, edges) >= .55:
            kept.append(s)
            anchors.extend([s.p0, s.p1])
        elif np.any(np.minimum(s.p0, s.p1) < box[0]) or np.any(np.maximum(s.p0, s.p1) > box[1]):
            kept.append(s)
    anchors = np.asarray(anchors).reshape(-1, 2)
    known = {id(s) for s in kept}
    for s in base:
        if id(s) in known or not len(anchors) or s.info.get("silta") or not s.info.get("korkeus"):
            continue
        if all(np.min(np.linalg.norm(anchors-p, axis=1)) < .75 for p in (s.p0, s.p1)):
            kept.append(s)
    # Täydennä vain vielä peittämätön osa. Kaksi rakennusrengasta voi osoittaa samaan mitattuun seinään.
    support = [(s.p0, s.direction if (s.p1-s.p0) @ s.direction > 0 else -s.direction, s.length) for s in kept if "kaari" not in s.info]
    additions = []
    for s in sorted(candidates, key=lambda item: -item.length):
        n = max(2, int(np.ceil(s.length/.25)))
        t = (np.arange(n)+.5)*s.length/n
        xy = s.p0 + t[:, None]*s.direction
        free = np.ones(n, bool)
        for a, d, length in support:
            if abs(d @ s.direction) < np.cos(np.radians(12)):
                continue
            delta = xy-a
            u = delta @ d
            free &= ~((u >= -.35) & (u <= length+.35) & (abs(delta[:, 0]*d[1]-delta[:, 1]*d[0]) < .40))
        for i,j in crop_runs(free):
            u = (s.points-s.p0) @ s.direction
            pts_run = s.points[(u >= i*s.length/n-.03) & (u <= j*s.length/n+.03)]
            if len(pts_run) < 5:
                continue
            t0,t1 = np.min((pts_run-s.p0) @ s.direction), np.max((pts_run-s.p0) @ s.direction)
            if t1-t0 < max(.9, opt.min_length):
                continue
            part = sp.Segment(s.p0+t0*s.direction, s.p0+t1*s.direction, s.direction, s.offset, pts_run, snapped=True)
            support.append((part.p0, part.direction, part.length))
            additions.append(part)
    if additions:
        sp.wall_info(additions, pts, heights, index, opt)
        for s in additions:
            s.info["mapSeed"] = True
    segments = kept + additions
    if guide.get("joinCorners"):
        join_corners(segments, pts, heights, index, opt.min_length)
    rings = [np.asarray(r)-origin for r in guide["rings"]]
    changes = clean_fronts(sp, segments, pts, heights, index, rings, box, opt)
    replaced = {i for _, group in changes for i in group}
    result = [s for i, s in enumerate(segments) if i not in replaced]
    history = []
    joined = set()
    for line, group in changes:
        replacement = None
        if line is not None:
            replacement = len(result)
            joined.add(replacement)
            result.append(line)
        history.append((replacement, [segments[i] for i in group]))

    hidden = {}
    new_fronts = {}
    opening_changes = []
    if result and index is not None:
        ends = np.array([[s.p0, s.p1] for s in result])
        outline = map_outline(rings, ends.min(axis=(0, 1)), ends.max(axis=(0, 1)))
        if outline is not None:
            (starts, axes, _, lengths), _ = outline
            outside = list(result)
            for start, direction, length in zip(starts, axes, lengths):
                if length >= .8:
                    outside.extend(fit_edge(sp, pts, heights, index, start, start + direction * length, None))
            use = (h >= .3) & (h < 12.)
            upper = sample[use]
            cloud = (upper, h[use], sp._GridIndex(upper[:, :2], 1.))
            hidden = behind_facade(result, outside, pts, heights, index, rings, box, joined, cloud, new_fronts, outline)
        if outline is not None and not guide.get("keepRecesses"):
            # Säilytystilan ulkopinnan viivat ovat varalla: niillä korvataan piilotettu
            # julkisivu, jonka eteen ei muuten jäisi viivaa eikä suljettua aukkoa.
            fronts = new_fronts
            hidden, opening_changes, new_fronts = straighten(sp, result, outline, edges, box, joined, candidates,
                                                             pts, heights, index, opt, fronts, hidden, cloud)

    for i in list(new_fronts):
        a, b = new_fronts[i]
        if np.linalg.norm(b-a) < opt.min_length:
            del new_fronts[i]
            del hidden[i]

    kept_indices = {}
    visible = []
    jambs = {i for _, members in opening_changes for i in members}
    for i, segment in enumerate(result):
        if i not in hidden and i not in jambs:
            kept_indices[i] = len(visible)
            visible.append(segment)
    if alternatives is not None:
        alternatives.extend((kept_indices.get(i), sources) for i, sources in history)
    for i, reason in hidden.items():
        replacement = None
        if i in new_fronts:
            a, b = new_fronts[i]
            direction = (b-a)/np.linalg.norm(b-a)
            ids = cloud[2].box(np.minimum(a,b)-.10, np.maximum(a,b)+.10)
            delta = upper[ids,:2]-a
            t = delta @ direction
            support = (t>=0) & (t<=np.linalg.norm(b-a)) & (abs(delta @ [-direction[1],direction[0]])<=.10)
            line = sp.Segment(a, b, direction, float(a @ [-direction[1], direction[0]]), upper[ids[support],:2], snapped=True)
            sp.wall_info([line], pts, heights, index, opt)
            line.info["mapSeed"] = True
            replacement = len(visible)
            visible.append(line)
        if alternatives is not None:
            tag = "behindMapFront" if guide.get("keepRecesses") else "shortMapInterior"
            result[i].info[tag] = reason
            alternatives.append((replacement, [result[i]]))
    for line, members in opening_changes:
        if alternatives is not None:
            alternatives.append((len(visible), [result[i] for i in members]))
        visible.append(line)
    return visible
