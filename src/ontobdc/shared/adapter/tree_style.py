from ontobdc.shared.adapter.terminal_color import TerminalColor


class TreeStyle:
    """The colours of every tree drawn in the terminal."""

    @staticmethod
    def title(text: str) -> str:
        """The root of the tree."""
        return f"{TerminalColor.BOLD}{text}{TerminalColor.RESET}"

    @staticmethod
    def name(text: str) -> str:
        """What the tree is of: a command, an event, a machine, or a branch that groups others."""
        return f"{TerminalColor.BOLD}{TerminalColor.CYAN}{text}{TerminalColor.RESET}"

    @staticmethod
    def detail(text: str) -> str:
        """What only completes another text, and what is not there. Branches are drawn like this too."""
        return f"{TerminalColor.GRAY}{text}{TerminalColor.RESET}"
