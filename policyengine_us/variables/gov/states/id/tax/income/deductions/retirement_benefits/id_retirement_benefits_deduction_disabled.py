from policyengine_us.model_api import *


class id_retirement_benefits_deduction_disabled(Variable):
    value_type = bool
    entity = Person
    label = "Classified as disabled for the Idaho retirement benefits deduction"
    documentation = """
    Idaho Code 63-3022A(4): "As used in this section, the word "disabled"
    shall mean an individual who is a disabled person described in section
    63-701, Idaho Code, or an individual who qualifies as a person with a
    "permanent disability" under section 49-117(7)(b)(iv), Idaho Code." The
    definition applies to the whole section, so it governs both the test of
    63-3022A(1)(a) (age 62 and classified as disabled) and, from 2025, the
    disability test for military retirement benefits in (1)(b)(i). Before
    2025 the same definition was 63-3022A(d). The model uses this variable
    only for military retirement benefits. For public pensions it uses
    the supplied classification or is_disabled because the payment of
    disability benefits does not identify the pension plan.

    Section 63-701(1)(d) describes "A disabled person who is recognized as
    disabled by the social security administration pursuant to title 42 of
    the United States Code", by the Railroad Retirement Board, or by "the
    office of management and budget pursuant to title 5", or, "if a person is
    not within the purview of, and is therefore not recognized as disabled
    by, any other entity listed in this paragraph", by the public employee
    retirement system or disability plan in which the person participates;
    63-701(1)(e), "A disabled veteran of any war engaged in by the United
    States" whose disability the Department of Veterans Affairs recognizes
    as service-connected to a degree of 10% or more, or who has a VA pension
    for nonservice-connected disabilities. Section 49-117(7)(b)(iv)
    describes a person whose physician certifies a mobility disability with
    "no expectation for a fundamental or marked change". The Form 39R
    instructions for 2024 and 2025 list the same groups, without the public
    employee plan.

    A supplied id_retirement_benefits_disability_classification (DISABLED or
    NOT_DISABLED) decides. When it is UNSPECIFIED, the person is classified
    as disabled if they receive Social Security disability insurance
    benefits (an award is the Social Security Administration's finding of
    disability under title 42), if is_disabled is true, or if they draw
    their own military retirement pay and have a VA disability on record.
    is_disabled stands in for the groups PolicyEngine has no input for, as
    it did for this deduction before this variable existed; it can also
    admit a disability that no listed group covers.

    The VA disability on record is veterans_benefits above zero,
    is_fully_disabled_service_connected_veteran or
    is_permanently_disabled_veteran. VA compensation starts at a rating of
    10%, and 63-701(1)(e) also lists a VA pension for nonservice-connected
    disabilities. The model takes the retirement pay to show the wartime
    service that 63-701(1)(e) asks for. In the VA's laws, a "veteran of any
    war" is a veteran who served "during a period of war" (38 U.S.C.
    101(12)), and the one that began on August 2, 1990 has no end date yet
    (38 U.S.C. 101(33)), so a career that ended after that date includes
    wartime service. Supply NOT_DISABLED for a retiree whose
    veterans_benefits are education benefits only, or who never served in a
    period of war. The model doesn't infer the classification
    from the SSI disability test or from permanent and total disability
    under 26 U.S.C. 22(e)(3); neither is a recognition the statute lists.
    Nor does it infer it from a VA disability of a person without military
    retirement pay: 63-701(1)(e) covers only "A disabled veteran of any war
    engaged in by the United States", and the model doesn't record wartime
    service. is_service_connected_disabled_veteran alone doesn't count
    either, because it includes a rating of 0%.
    Blindness alone doesn't count: 63-701(1)(g) lists it as a separate
    group, not as a disabled person.

    A supplied id_retirement_benefits_disability_classification applies only
    to the year supplied. Each person's value depends only on their own
    inputs, apart from the carry-over of is_disabled and
    social_security_disability: an entry of either carries into a later
    year only when no one has an entry of it for that year, so once anyone
    enters one for a year, a person whose value was entered only for an
    earlier year has false or zero in that year. Enter them for every year
    calculated. Supply
    id_retirement_benefits_disability_classification rather than setting
    this variable: an input here applies to every person in the simulation,
    and people without a value get false.
    """
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/title63/t63ch30/sect63-3022a/",
        "https://legislature.idaho.gov/statutesrules/idstat/title63/t63ch7/sect63-701/",
        "https://legislature.idaho.gov/statutesrules/idstat/title49/t49ch1/sect49-117/",
        # 38 U.S.C. 101(11), (12) and (33): veteran of any war.
        "https://uscode.house.gov/us/usc/t38/s101/",
        # 38 U.S.C. 1114(a): VA compensation starts at a rating of 10%.
        "https://uscode.house.gov/us/usc/t38/s1114/#a",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=45",
    )

    def formula(person, period, parameters):
        classification = person(
            "id_retirement_benefits_disability_classification", period
        )
        values = classification.possible_values
        # 63-701(1)(d): recognized as disabled by the Social Security
        # Administration under title 42, which the person's own disability
        # insurance award shows.
        receives_ssdi = person("social_security_disability", period) > 0
        # The groups PolicyEngine has no input for.
        legacy = person("is_disabled", period)
        # 63-701(1)(e): a veteran of a war with a VA service-connected rating
        # of 10% or more, or with a VA pension. The person's own military
        # retirement pay stands for the wartime service.
        va_disability = (
            (person("veterans_benefits", period) > 0)
            | person("is_fully_disabled_service_connected_veteran", period)
            | person("is_permanently_disabled_veteran", period)
        )
        disabled_veteran = va_disability & (
            person("military_retirement_pay", period) > 0
        )
        return where(
            classification == values.UNSPECIFIED,
            receives_ssdi | legacy | disabled_veteran,
            classification == values.DISABLED,
        )
