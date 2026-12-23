"""Bounded declarative list behavior; no commands or executable expressions."""
from typing import Annotated, Literal
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, model_validator

Text = Annotated[str, Field(min_length=1, max_length=200)]

def _safe_key(value: str) -> str:
    if value.casefold() in {"__proto__", "prototype", "constructor"}:
        raise ValueError("reserved key")
    return value

Key = Annotated[Text, AfterValidator(_safe_key)]

class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

class Condition(Contract):
    field: Key
    op: Literal["eq", "neq"]
    value: Annotated[str, Field(max_length=200)]

class Aggregate(Contract):
    key: Key
    label: Text
    conditions: list[Condition] = Field(max_length=100)
    kind: Literal["count", "sum"] = "count"
    field: Key | None = None
    format: Literal["currency"] | None = None
    currencyField: Key | None = None

    @model_validator(mode="after")
    def aggregate_shape(self):
        if (self.kind == "sum") != (self.field is not None) or (self.format is not None and self.kind != "sum") or (self.currencyField is not None and self.kind != "sum"):
            raise ValueError("invalid aggregate shape")
        return self

class ExportColumn(Contract):
    key: Key
    label: Text

class Export(Contract):
    filenamePrefix: Text
    delimiter: Literal[";"]
    columns: list[ExportColumn] = Field(min_length=1, max_length=100)

class Resume(Contract):
    resumeNodeId: Text
    businessStatus: Text
    actionLabelPrefix: Text
    createScreen: Text
    detailScreen: Text

class Notice(Contract):
    aggregate: Key
    text: Text

class When(Contract):
    aggregate: Key
    op: Literal["gt"]
    value: int | float

class Variant(Contract):
    when: When | None = None
    text: Text

class Insight(Contract):
    key: Key | None = None
    label: Text
    variants: list[Variant] = Field(max_length=100)

class PresetOption(Contract):
    value: Text
    label: Text

class ListPreset(Contract):
    key: Key
    label: Text
    field: Key
    kind: Literal["choice", "date", "actor"]
    options: list[PresetOption] = Field(min_length=2, max_length=20)
    completionField: Key | None = None
    completionValue: Text = "completed"
    completionValues: list[Text] | None = Field(default=None,min_length=1,max_length=20)

    @model_validator(mode="after")
    def shape(self):
        values = [option.value for option in self.options]
        if len(set(values)) != len(values) or "all" not in values:
            raise ValueError("invalid preset options")
        if self.kind == "date" and not set(values) <= {"all", "today", "week", "overdue"}:
            raise ValueError("invalid date preset")
        if self.kind == "actor" and not set(values) <= {"all", "mine"}:
            raise ValueError("invalid actor preset")
        if self.kind != "date" and (self.completionField is not None or self.completionValues is not None):
            raise ValueError("completion field only allowed for date preset")
        return self

class RoleFocusOption(Contract):
    key: Key
    label: Text
    description: Text | None = None
    insightLineKeys: list[Key] | None = Field(default=None, max_length=100)

class RoleFocus(Contract):
    options: list[RoleFocusOption] = Field(min_length=1, max_length=8)
    defaultKey: Key = "all"

class UrlFilter(Contract):
    """Uebernahme eines Filters aus der Adresszeile (Sprung aus einer anderen Maske, z. B. Kundenakte -> OP-Liste).

    Filtert exakt (``eq``) auf ``field``; ``labelParam`` traegt den lesbaren Wert fuer den Filterchip. Das Feld muss
    die Listenquelle liefern, es muss keine sichtbare Spalte sein (eine Kunden-ID gehoert nicht in die Tabelle).
    """
    param: Key
    field: Key
    label: Text
    labelParam: Key | None = None

class ListExperience(Contract):
    roleFocus: RoleFocus | None = None
    urlFilters: list[UrlFilter] = Field(default_factory=list, max_length=4)
    presets: list[ListPreset] = Field(default_factory=list, max_length=8)
    searchFields: list[Key] = Field(min_length=1, max_length=100)
    aggregates: list[Aggregate] = Field(max_length=100)
    export: Export
    workflowResume: Resume | None = None
    notice: Notice | None = None
    insightLines: list[Insight] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def references(self):
        if self.roleFocus:
            focus_keys = [entry.key for entry in self.roleFocus.options]
            insight_keys = [line.key for line in self.insightLines]
            if len(set(focus_keys)) != len(focus_keys) or self.roleFocus.defaultKey not in focus_keys:
                raise ValueError("invalid role focus options")
            if any(key is None for key in insight_keys) or len(set(insight_keys)) != len(insight_keys):
                raise ValueError("role focus needs unique insight keys")
            for option in self.roleFocus.options:
                if option.insightLineKeys is not None and (len(set(option.insightLineKeys)) != len(option.insightLineKeys) or not set(option.insightLineKeys) <= set(insight_keys)):
                    raise ValueError("unknown role focus insight")
        url_params = [entry.param for entry in self.urlFilters] + [
            entry.labelParam for entry in self.urlFilters if entry.labelParam]
        if len(set(url_params)) != len(url_params):
            raise ValueError("duplicate url filter param")
        preset_keys = [entry.key for entry in self.presets]
        if len(set(preset_keys)) != len(preset_keys):
            raise ValueError("duplicate preset key")
        keys = [entry.key for entry in self.aggregates]
        exports = [entry.key for entry in self.export.columns]
        if len(set(keys)) != len(keys) or len(set(exports)) != len(exports) or len(set(self.searchFields)) != len(self.searchFields):
            raise ValueError("duplicate list keys")
        references = ([self.notice.aggregate] if self.notice else []) + [
            variant.when.aggregate for line in self.insightLines for variant in line.variants if variant.when]
        if any(key not in keys for key in references):
            raise ValueError("unknown aggregate reference")
        return self


def validate_list_experience(definition: dict) -> list[str]:
    if "listExperience" not in definition:
        return []
    try:
        metadata = definition["listExperience"]
        if isinstance(metadata, dict) and "workflowResume" in metadata and metadata["workflowResume"] is None:
            return ["listenvertrag_ungueltig"]
        if isinstance(metadata, dict) and any(isinstance(aggregate, dict) and any(
                key in aggregate and aggregate[key] is None for key in ("kind", "field", "format", "currencyField"))
                for aggregate in metadata.get("aggregates", []) if isinstance(metadata.get("aggregates"), list)):
            return ["listenvertrag_ungueltig"]
        experience = ListExperience.model_validate(metadata)
        tables = definition.get("tables") or []
        if definition.get("mode") != "list" or not tables or not isinstance(tables[0], dict):
            return ["listenvertrag_benoetigt_listenmaske_mit_tabelle"]
        columns = {column.get("key") for column in tables[0].get("columns", []) if isinstance(column, dict)}
        used = set(experience.searchFields) | {column.key for column in experience.export.columns} | {
            condition.field for aggregate in experience.aggregates for condition in aggregate.conditions} | {
            aggregate.field for aggregate in experience.aggregates if aggregate.field is not None} | {
            aggregate.currencyField for aggregate in experience.aggregates if aggregate.currencyField is not None}
        used |= {preset.field for preset in experience.presets} | {preset.completionField for preset in experience.presets if preset.completionField}
        if experience.presets and tables[0].get("serverPagination") is True:
            return ["listenpresets_benoetigen_vollbestand"]
        if not used <= columns:
            return ["listenvertrag_feld_nicht_deklariert"]
        return []
    except (ValidationError, TypeError, ValueError):
        return ["listenvertrag_ungueltig"]
