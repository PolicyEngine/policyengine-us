from policyengine_us.model_api import *


class medicaid_applicant_expects_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    default_value = False
    label = (
        "Expects to file a federal tax return, as told to Medicaid or the Marketplace"
    )
    documentation = (
        "Enter true for a tax unit that isn't required to file but told Medicaid "
        "or the Marketplace that it will, for example to get advance payments "
        "of the premium tax credit, which require that attestation (45 CFR "
        "155.310(d)(2)(ii)(A)). Its head and spouse then get the tax-filer "
        "household rule of 42 CFR 435.603(f)(1), and its dependents the rule "
        "of (f)(2) with that paragraph's exceptions. It doesn't make the unit "
        "file a return. A different household can change who qualifies for "
        "Medicaid, CHIP or a Basic Health Program, and through that the "
        "premium tax credit and other benefits. False, the default, means that "
        "nothing was entered: the "
        "model then treats the unit as expecting to file if tax_unit_is_filer "
        "is true or the unit loses the earned income credit solely because a "
        "state entry shows part-time attendance, and a unit that would file "
        "only for the premium tax credit "
        "gets the non-filer rules. Below the filing threshold without "
        "refundable credits, report a voluntary return here or it may be "
        "treated as unfiled. A dependent past child age whose spouse is "
        "claimed elsewhere can then lose the parent and the parent's "
        "income from their household while retaining the spouse."
    )
    reference = (
        "https://www.ecfr.gov/current/title-45/section-155.310#p-155.310(d)(2)(ii)(A)",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)",
    )
