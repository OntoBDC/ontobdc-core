from typing import Dict, List


class CommandExamples:
    """
    The examples of a command, as the shell takes them.
    """

    @staticmethod
    def as_shell(examples: List[Dict[str, str]]) -> str:
        """
        Return each example as a comment with what it does and the command below it, so the whole block can be copied.
        """
        return "\n".join(f"# {example['description']}\n{example['command']}" for example in examples)
