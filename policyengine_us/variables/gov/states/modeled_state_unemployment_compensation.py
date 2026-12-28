from policyengine_us.model_api import *


class modeled_state_unemployment_compensation(Variable):
    value_type = float
    entity = Person
    label = "modeled state unemployment compensation"
    unit = USD
    documentation = (
        "Unemployment compensation computed from the modeled state "
        "unemployment insurance programs. Each program counts from the "
        "first year its implementation is verified. The state models usually "
        "share the modeling choices that follow; each state's documentation "
        "gives its own timing and exceptions. Each person's inputs describe "
        "one claim whose benefit year the calendar year covers, starting "
        "from the full maximum benefit amount, so a balance or waiting week "
        "carried across January 1 is not modeled. Unless a state's "
        "documentation says otherwise, the inputs describe a first claim, or "
        "a later one that has already met the state's requalification test "
        "for a new benefit year; that test is not modeled. January 1 is the "
        "usual date on which parameters are read, so a mid-year change, such as a "
        "July 1 maximum, usually applies from the next calendar year. The "
        "weekly earnings input describes a representative "
        "claimed week and applies only to partial benefits. The state of "
        "residence stands in for the state that pays the claim, so "
        "interstate claims are not modeled. Extended benefits, emergency "
        "waivers and special classes of workers are not modeled."
    )
    definition_period = YEAR
    adds = "gov.states.household.modeled_state_unemployment_compensation"
