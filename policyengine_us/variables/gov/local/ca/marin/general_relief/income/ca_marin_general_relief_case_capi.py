from policyengine_us.model_api import *


def child_relationship_entered(person, year):
    # Core fills missing cells with false when another person answers.
    simulation = person.simulation
    name = "is_child_of_tax_head"
    if not has_input_for_period(simulation, name, year):
        return person.filled_array(False)

    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )

    def entered(record):
        values = record.get(name)
        if not isinstance(values, dict):
            values = {default: values}
        return any(
            value is not None and to_period(key).start.year == year.start.year
            for key, value in values.items()
        )

    answers = [entered(record) for record in situation.get("people", {}).values()]
    # An array supplied directly covers everyone. Axes repeat the original rows.
    if not any(answers) or person.count % len(answers):
        return person.filled_array(True)
    return np.tile(answers, person.count // len(answers))


class ca_marin_general_relief_case_capi(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "CAPI paid in the person's own Marin County General Relief case"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = (
        # PDF pages 20-21,24 (Sections 4.6, 4.6.3 and 4.9).
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20"
    )

    def formula(person, period, parameters):
        # Section 4.6.3 gives unmarried partners separate cases, and Section
        # 4.6.1 counts the income of both spouses.
        # The marital unit includes the applicant and a separately filing
        # spouse. Tax roles also identify spouses without a marital link.
        capi = person("ca_capi_person", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        tax_unit_capi = person.tax_unit.sum(capi * head_or_spouse)
        marital_unit_capi = person.marital_unit.sum(capi)
        return max_(tax_unit_capi, marital_unit_capi)

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief.eligibility
        year = period.this_year
        young = person("age_in_month", period) < p.separate_case_age
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        capi = person("ca_capi_person", period)
        tax_unit_capi = person.tax_unit.sum(capi * head_or_spouse)
        marital_unit_capi = person.marital_unit.sum(capi)
        dependent = person("is_tax_unit_dependent", year)
        # Sections 4.6 and 4.9 count an identified child's CAPI. A tax
        # claim alone does not identify the child. When an older dependent
        # has a separate case, infer a shared case for the younger dependent
        # only if the relationship was left blank and no partner was identified.
        separate = (
            dependent
            & ~young
            & person("ca_marin_general_relief_eligible_person", period)
            & (marital_unit_capi == 0)
        )
        partner = person("is_unmarried_partner_of_household_head", year)
        in_claimant_case = (
            dependent
            & young
            & (
                person("is_child_of_tax_head", year)
                | (
                    person.tax_unit.any(separate)
                    & ~partner
                    & ~child_relationship_entered(person, year)
                )
            )
        )
        child_capi = person.tax_unit.sum(capi * in_claimant_case)
        # Older dependents still count the claimant's CAPI but do not
        # share a sibling's income (Section 4.6.3).
        shared = tax_unit_capi + child_capi * (head_or_spouse | in_claimant_case)
        return max_(shared, marital_unit_capi)
