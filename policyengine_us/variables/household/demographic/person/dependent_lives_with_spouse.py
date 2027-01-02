from policyengine_us.model_api import *


def paired_dependent(person, period):
    """Infer marriage independently of an entry about sharing a home."""
    in_couple = person.marital_unit.nb_persons() == 2
    partner_is_head_or_spouse = spouse(person, period, "is_tax_unit_head_or_spouse")
    # A taxpayer's spouse is never the taxpayer's dependent
    # (IRC 152(d)(2)(H)). A marital unit that pairs a dependent with the
    # head or spouse of the dependent's own tax unit is the single default
    # unit created when a situation lists no marital units, not a marriage.
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    partner_tax_unit = person.marital_unit.sum(tax_unit) - tax_unit
    paired_with_own_filer = partner_is_head_or_spouse & (partner_tax_unit == tax_unit)
    return in_couple & ~paired_with_own_filer


def married_dependent(person, period):
    """A decree, unlike living apart, ends marriage under IRC 7703(a)(2)."""
    status = person("dependent_marital_status", period)
    values = status.possible_values
    inferred = paired_dependent(person, period) & ~person("is_separated", period)
    return where(status == values.UNSPECIFIED, inferred, status == values.MARRIED)


def inferred_shared_home(person, period):
    """Whether a dependent without an answer of their own lives with their spouse."""
    status = person("dependent_marital_status", period)
    return (
        (status != status.possible_values.UNMARRIED)
        & paired_dependent(person, period)
        & ~person("is_separated", period)
    )


def dependent_uses_separate_loss_limit(person, period):
    """IRC 1211(b) applies even if the spouses live apart all year."""
    status = person("dependent_marital_status", period)
    reported_together = person("dependent_lives_with_spouse", period)
    return (reported_together & (status == status.possible_values.UNSPECIFIED)) | (
        person("is_tax_unit_dependent", period) & married_dependent(person, period)
    )


class dependent_lives_with_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Dependent lives with their spouse"
    documentation = """
    Whether a dependent is married and lives with their spouse, read from the
    dependent's own marital unit (an unmarried person, or a married and
    co-habiting couple) rather than from the claimant's filing status. A
    dependent does not file a joint return (IRC 152(b)(2)), so a dependent
    who lives with their spouse has zero IRC 86(c) base amounts. The
    IRC 1211(b) separate loss limit also applies to married dependents
    living apart.
    """
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86#c_1_C",
        "https://www.law.cornell.edu/uscode/text/26/152#b_2",
        "https://www.law.cornell.edu/uscode/text/26/152#d_2_H",
        "https://www.law.cornell.edu/uscode/text/26/7703#a",
    )

    def formula(person, period, parameters):
        return inferred_shared_home(person, period)
