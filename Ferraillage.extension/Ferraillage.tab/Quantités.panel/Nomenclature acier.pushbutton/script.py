# -*- coding: utf-8 -*-
"""Calcule le poids de chaque armature (kg) et cree / met a jour
la nomenclature acier par diametre avec le total general."""

import math
import os
import tempfile

from pyrevit import revit, DB, forms, script
from Autodesk.Revit.DB.Structure import Rebar

doc = revit.doc
app = doc.Application
output = script.get_output()

NOM_PARAM = u"Poids acier (kg)"
NOM_NOMENCLATURE = u"Nomenclature acier (kg)"
DENSITE = 7850.0          # kg/m3, acier
PIED = 0.3048             # m


# ------------------------------------------------ parametre partage Poids
def trouver_parametre():
    it = doc.ParameterBindings.ForwardIterator()
    while it.MoveNext():
        if it.Key.Name == NOM_PARAM:
            return it.Key
    return None


def creer_parametre():
    ancien = app.SharedParametersFilename
    chemin = os.path.join(tempfile.gettempdir(), "pyrevit_ferraillage_params.txt")
    if not os.path.exists(chemin):
        open(chemin, "w").close()
    try:
        app.SharedParametersFilename = chemin
        fichier = app.OpenSharedParameterFile()
        groupe = fichier.Groups.get_Item("Ferraillage") or fichier.Groups.Create("Ferraillage")
        definition = groupe.Definitions.get_Item(NOM_PARAM)
        if definition is None:
            opts = DB.ExternalDefinitionCreationOptions(NOM_PARAM, DB.SpecTypeId.Number)
            definition = groupe.Definitions.Create(opts)
        cats = app.Create.NewCategorySet()
        cats.Insert(doc.Settings.Categories.get_Item(DB.BuiltInCategory.OST_Rebar))
        binding = app.Create.NewInstanceBinding(cats)
        doc.ParameterBindings.Insert(definition, binding, DB.GroupTypeId.Data)
    finally:
        if ancien:
            app.SharedParametersFilename = ancien
    return trouver_parametre()


def poids_kg(barre):
    d = barre.get_Parameter(DB.BuiltInParameter.REBAR_BAR_DIAMETER).AsDouble() * PIED
    l = barre.get_Parameter(DB.BuiltInParameter.REBAR_ELEM_TOTAL_LENGTH).AsDouble() * PIED
    return math.pi * d * d / 4.0 * l * DENSITE


# ------------------------------------------------ nomenclature
def ajouter_champ(definition, param_id, titre, total=False, metres=False):
    for sf in definition.GetSchedulableFields():
        if sf.ParameterId == param_id:
            champ = definition.AddField(sf)
            champ.ColumnHeading = titre
            if total:
                try:
                    champ.DisplayType = DB.ScheduleFieldDisplayType.Totals
                except Exception:
                    pass
            if metres:
                try:
                    fo = DB.FormatOptions(DB.UnitTypeId.Meters)
                    fo.Accuracy = 0.01
                    champ.SetFormatOptions(fo)
                except Exception:
                    pass
            return champ
    return None


def creer_nomenclature(param_poids_id):
    for v in DB.FilteredElementCollector(doc).OfClass(DB.ViewSchedule):
        if v.Name == NOM_NOMENCLATURE:
            doc.Delete(v.Id)
            break
    vue = DB.ViewSchedule.CreateSchedule(doc, DB.ElementId(DB.BuiltInCategory.OST_Rebar))
    vue.Name = NOM_NOMENCLATURE
    d = vue.Definition
    champ_type = ajouter_champ(d, DB.ElementId(DB.BuiltInParameter.ELEM_TYPE_PARAM), u"Type")
    ajouter_champ(d, DB.ElementId(DB.BuiltInParameter.REBAR_BAR_DIAMETER), u"Diamètre")
    ajouter_champ(d, DB.ElementId(DB.BuiltInParameter.REBAR_ELEM_QUANTITY_OF_BARS),
                  u"Nombre de barres", total=True)
    ajouter_champ(d, DB.ElementId(DB.BuiltInParameter.REBAR_ELEM_TOTAL_LENGTH),
                  u"Longueur totale (m)", total=True, metres=True)
    ajouter_champ(d, param_poids_id, u"Poids (kg)", total=True)
    d.IsItemized = False
    if champ_type is not None:
        d.AddSortGroupField(DB.ScheduleSortGroupField(champ_type.FieldId))
    d.ShowGrandTotal = True
    d.ShowGrandTotalTitle = True
    d.GrandTotalTitle = u"TOTAL"
    return vue


# ------------------------------------------------ execution
barres = list(DB.FilteredElementCollector(doc).OfClass(Rebar))
if not barres:
    forms.alert(u"Aucune armature dans le modèle.", exitscript=True)

t = DB.Transaction(doc, u"Nomenclature acier")
t.Start()
try:
    definition = trouver_parametre() or creer_parametre()
    if definition is None:
        raise Exception(u"Impossible de créer le paramètre « {0} ».".format(NOM_PARAM))

    total = 0.0
    par_type = {}
    for b in barres:
        p = b.LookupParameter(NOM_PARAM)
        if p is None or p.IsReadOnly:
            continue
        kg = round(poids_kg(b), 2)
        p.Set(kg)
        total += kg
        nom = doc.GetElement(b.GetTypeId()).get_Parameter(
            DB.BuiltInParameter.SYMBOL_NAME_PARAM).AsString()
        par_type[nom] = par_type.get(nom, 0.0) + kg

    vue = creer_nomenclature(definition.Id)
    t.Commit()
except Exception:
    t.RollBack()
    raise

revit.uidoc.ActiveView = vue

output.print_md(u"## Nomenclature acier — {0} ensembles d'armatures".format(len(barres)))
for nom in sorted(par_type):
    output.print_md(u"- **{0}** : {1:.1f} kg".format(nom, par_type[nom]))
output.print_md(u"### TOTAL : {0:.1f} kg".format(total))
