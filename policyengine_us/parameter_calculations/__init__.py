"""Functions that calculate parameters whose values their files can't state.

A parameter file names one of them in ``metadata.calculated``, with the
parameters it reads as ``inputs``. Core calls it while it builds the
parameters, after its inputs have their values, and again when a reform
changes an input.
"""
