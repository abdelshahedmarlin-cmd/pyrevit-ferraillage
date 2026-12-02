# -*- coding: utf-8 -*-
"""Copie tout le ferraillage d'une semelle de reference
(nappes + attentes + cadres) vers toutes les semelles du meme type."""

from pyrevit import revit, DB, forms, script
from Autodesk.Revit.DB.Structure import Rebar

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

TOL = 0.01  # tolerance en pieds (~3 mm)
CAT_FOND = DB.ElementId(DB.BuiltInCategory.OST_StructuralFoundation)


# ---------------------------------------------------------------- outils
def bbox(el):
    return el.get_BoundingBox(None)


def centre_xy(bb):
    return DB.XYZ((bb.Min.X + bb.Max.X) / 2.0, (bb.Min.Y + bb.Max.Y) / 2.0, 0)


def point_xy(el):
    p = el.Location.Point
    return DB.XYZ(p.X, p.Y, 0)


def poteau_sur_semelle(semelle, poteaux):
    """Poteau dont le pied est au dessus de la semelle et le centre dans la semelle."""
    bs = bbox(semelle)
    for p in poteaux:
        bp = bbox(p)
        if bp is None:
            continue
        c = centre_xy(bp)
        if (abs(bp.Min.Z - bs.Max.Z) < TOL
                and bs.Min.X < c.X < bs.Max.X
                and bs.Min.Y < c.Y < bs.Max.Y):
            return p
    return None


def meme_orientation(a, b):
    return (a.FacingOrientation.IsAlmostEqualTo(b.FacingOrientation)
            and a.HandOrientation.IsAlmostEqualTo(b.HandOrientation))


def copier_barre(barre, vecteur, hote_id):
    nouveaux = list(DB.ElementTransformUtils.CopyElement(doc, barre.Id, vecteur))
    if not nouveaux:
        raise Exception(u"copie vide pour la barre {0}".format(barre.Id))
    for nid in nouveaux:
        nb = doc.GetElement(nid)
        if isinstance(nb, Rebar) and nb.GetHostId() != hote_id:
            nb.SetHostId(doc, hote_id)
    return nouveaux


# ---------------------------------------------------- semelle de reference
src = None
selection = [doc.GetElement(i) for i in uidoc.Selection.GetElementIds()]
semelles_sel = [e for e in selection if e.Category and e.Category.Id == CAT_FOND]
if len(semelles_sel) == 1:
    src = semelles_sel[0]
else:
    try:
        choix = revit.pick_element(u"Clique sur la semelle de référence")
    except Exception:
        choix = None
    if choix is not None and choix.Category and choix.Category.Id == CAT_FOND:
        src = choix

if src is None:
    forms.alert(u"Il faut choisir une seule semelle (catégorie Fondations).",
                exitscript=True)

poteaux = list(DB.FilteredElementCollector(doc)
               .OfCategory(DB.BuiltInCategory.OST_StructuralColumns)
               .WhereElementIsNotElementType())
toutes_barres = list(DB.FilteredElementCollector(doc).OfClass(Rebar))


def barres_de(hote_id):
    return [b for b in toutes_barres if b.GetHostId() == hote_id]


def dedans(bb, boite):
    """La barre est entierement a l'interieur de la boite."""
    return (bb.Min.X > boite.Min.X - TOL and bb.Max.X < boite.Max.X + TOL
            and bb.Min.Y > boite.Min.Y - TOL and bb.Max.Y < boite.Max.Y + TOL
            and bb.Min.Z > boite.Min.Z - TOL and bb.Max.Z < boite.Max.Z + TOL)


pot_src = poteau_sur_semelle(src, poteaux)
bb_src = bbox(src)

# Barres entierement dans la semelle (nappes, cadres) -> hote semelle
# Barres hebergees dans le poteau et qui en sortent (attentes) -> hote poteau
barres_sem, barres_pot = [], []
for b in toutes_barres:
    bb = bbox(b)
    hote = b.GetHostId()
    if bb is None:
        continue
    if dedans(bb, bb_src) or hote == src.Id:
        barres_sem.append(b)
    elif pot_src is not None and hote == pot_src.Id:
        barres_pot.append(b)

if not barres_sem and not barres_pot:
    forms.alert(u"La semelle choisie n'a aucun ferraillage.", exitscript=True)

decal_pot = (centre_xy(bbox(pot_src)) - point_xy(src)) if pot_src is not None else None

cibles = [s for s in DB.FilteredElementCollector(doc)
          .OfCategory(DB.BuiltInCategory.OST_StructuralFoundation)
          .WhereElementIsNotElementType()
          if s.Id != src.Id and s.GetTypeId() == src.GetTypeId()]

if not cibles:
    forms.alert(u"Aucune autre semelle du même type.", exitscript=True)

message = (u"Semelle de référence : {0} ensembles dans la semelle, {1} dans le poteau.\n"
           u"{2} semelles du même type trouvées.\n\nCopier le ferraillage ?"
           ).format(len(barres_sem), len(barres_pot), len(cibles))
if not forms.alert(message, yes=True, no=True):
    script.exit()

# ------------------------------------------------------------- copie
ok, ignorees, erreurs = [], [], []

t = DB.Transaction(doc, u"Copier ferraillage semelles")
t.Start()
try:
    # Les barres situees dans la semelle de reference y sont hebergees
    for b in barres_sem:
        if b.GetHostId() != src.Id:
            b.SetHostId(doc, src.Id)

    for s in cibles:
        if not meme_orientation(s, src):
            ignorees.append((s, u"orientation différente"))
            continue
        if barres_de(s.Id):
            ignorees.append((s, u"semelle déjà ferraillée"))
            continue

        pot = None
        if barres_pot:
            pot = poteau_sur_semelle(s, poteaux)
            if pot is None:
                ignorees.append((s, u"pas de poteau sur la semelle"))
                continue
            if barres_de(pot.Id):
                ignorees.append((s, u"poteau déjà ferraillé"))
                continue
            if not meme_orientation(pot, pot_src):
                ignorees.append((s, u"poteau orienté différemment"))
                continue
            decal = centre_xy(bbox(pot)) - point_xy(s)
            if not decal.IsAlmostEqualTo(decal_pot, TOL):
                ignorees.append((s, u"poteau décalé par rapport à la semelle"))
                continue

        vecteur = s.Location.Point - src.Location.Point
        st = DB.SubTransaction(doc)
        st.Start()
        try:
            ids = []
            for b in barres_sem:
                ids += copier_barre(b, vecteur, s.Id)
            for b in barres_pot:
                ids += copier_barre(b, vecteur, pot.Id)
            st.Commit()
            ok.append((s, ids))
        except Exception as ex:
            st.RollBack()
            erreurs.append((s, str(ex)))
    t.Commit()
except Exception:
    t.RollBack()
    raise

# Verification apres validation : Revit peut supprimer une barre a la fin
attendu = len(barres_sem) + len(barres_pot)
incompletes = []
for s, ids in ok:
    restants = [i for i in ids if doc.GetElement(i) is not None]
    if len(restants) != attendu:
        incompletes.append((s, len(restants)))

# ------------------------------------------------------------- rapport
output.print_md(u"## Copier ferraillage — résultat")
output.print_md(u"**Semelle de référence :** {0}".format(output.linkify(src.Id)))
output.print_md(u"**Ferraillées : {0}** · Ignorées : {1} · Erreurs : {2}".format(
    len(ok), len(ignorees), len(erreurs)))

if incompletes:
    output.print_md(u"### Incomplètes (barres supprimées par Revit)")
    for s, n in incompletes:
        output.print_md(u"- {0} : {1} ensembles sur {2}".format(
            output.linkify(s.Id), n, attendu))
if ignorees:
    output.print_md(u"### Ignorées")
    for s, raison in ignorees:
        output.print_md(u"- {0} : {1}".format(output.linkify(s.Id), raison))
if erreurs:
    output.print_md(u"### Erreurs")
    for s, msg in erreurs:
        output.print_md(u"- {0} : {1}".format(output.linkify(s.Id), msg))
