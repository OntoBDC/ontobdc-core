class RequiredParameterMissingError(ValueError):
    """
    A command needed a parameter that the context does not carry.

    Names the parameter, so that whoever reads the failure knows what to give: the flag that sets it, or the
    environment the strategy that derives it reads from.
    """

    def __init__(self, parameter: str) -> None:
        super().__init__(f"Required parameter is missing from the command context: {parameter}")
        self.parameter: str = parameter
