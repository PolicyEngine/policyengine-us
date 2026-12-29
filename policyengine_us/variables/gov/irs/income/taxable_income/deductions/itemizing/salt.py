from policyengine_us.model_api import *
from policyengine_us.tools.tax_unit_roles import payment_role_entries


def payments_count_on_return(tax_unit, period):
    # Count only nondependents' payments unless the return may be missing
    # a filer: no identified filer, a missing joint filer, or a spouse
    # treated as a dependent in a two-person marriage on this return.
    person = tax_unit.members
    dependent = person("is_tax_unit_dependent", period)
    entered = payment_role_entries(person, period, "is_tax_unit_dependent")
    marriage = person.marital_unit
    unit_id = tax_unit.members_entity_id
    pair = (marriage.nb_persons() == 2) & (
        marriage.min(unit_id) == marriage.max(unit_id)
    )
    # Another family's dependent entry can replace the usual formula with
    # false. Restore it only for Schedule A and only with identified filers.
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    couple = tax_unit.any(pair & head & marriage.any(spouse))
    supplied = tax_unit("tax_unit_roles_supplied", period)
    dependent = where(
        ~entered & tax_unit.project(couple | supplied), ~head & ~spouse, dependent
    )
    filers = tax_unit.sum(~dependent)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    missing_spouse = dependent & pair & marriage.any(~dependent)
    unresolved = (filers == 0) | (joint & (filers <= 1)) | tax_unit.any(missing_spouse)

    # Age or a younger marriage can displace the only earner. Return AGI
    # doesn't identify that person. Check each filer's own income before
    # aggregating so that one spouse's loss cannot cancel the other's pay.
    declared = supplied | tax_unit.any(
        entered
        | payment_role_entries(person, period, "is_tax_unit_head")
        | payment_role_entries(person, period, "is_tax_unit_spouse")
    )
    earned = person("earned_income", period)
    missing_earner = ~declared & tax_unit.any(dependent & (earned > 0))
    if missing_earner.any():
        has_income = (
            (earned != 0)
            | (person("market_income", period) != 0)
            | (person("social_security", period) != 0)
            | (person("irs_gross_income", period) != 0)
        )
        unresolved |= missing_earner & ~tax_unit.any(~dependent & has_income)
    return ~dependent | tax_unit.project(unresolved)


def filer_real_estate_taxes(tax_unit, period):
    eligible = payments_count_on_return(tax_unit, period)
    return tax_unit.sum(
        where(eligible, tax_unit.members("real_estate_taxes", period), 0)
    )


class salt(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "State and local taxes subject to the SALT deduction"
    unit = USD
    reference = "https://www.ecfr.gov/current/title-26/section-1.164-1"

    def formula(tax_unit, period, parameters):
        sources = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.sources
        total = tax_unit.empty_array()
        for source in sources:
            if source == "real_estate_taxes":
                total += filer_real_estate_taxes(tax_unit, period)
            else:
                total += add(tax_unit, period, [source])
        return total
