from policyengine_us.model_api import *


class wv_works_is_emancipated(Variable):
    value_type = bool
    entity = Person
    label = "Emancipated for West Virginia WORKS"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=337"
    defined_for = StateCode.WV
    documentation = (
        "Defaults to marriage as the inputs record it: a marital unit of two, a "
        "tax unit spouse, a tax filer who files jointly, separately "
        "or as a surviving spouse, or a person marked as separated or as a "
        "surviving spouse. Supply emancipation status when it is known from a "
        "court order or a past marriage."
    )

    def formula(person, period, parameters):
        year = period.this_year
        head = person("is_tax_unit_head", year)
        spouse = person("is_tax_unit_spouse", year)
        married_head = head & person.tax_unit.any(spouse)
        # The spouse can live elsewhere, so the tax unit's filing status can be
        # the only sign of the marriage. It describes the head, not dependents. A
        # tax unit of minors has no inferred head, so its oldest member files.
        age = person("age", year)
        oldest = age == person.tax_unit.max(age)
        filer = head | (~person.tax_unit.any(head) & oldest)
        filing_status = person.tax_unit("filing_status", year)
        status = filing_status.possible_values
        files_as_married = filer & (
            (filing_status == status.JOINT)
            | (filing_status == status.SEPARATE)
            | (filing_status == status.SURVIVING_SPOUSE)
        )
        separated_or_widowed = person("is_separated", year) | person(
            "is_surviving_spouse", year
        )
        return (
            (person.marital_unit.nb_persons() > 1)
            | spouse
            | married_head
            | files_as_married
            | separated_or_widowed
        )
