# CSC339 
# maram alhassan(445200454)
# Wesal Alnoamani(444204758)
# Reem  Alaqeely(445200429)

from dataclasses import dataclass, field
from typing import Dict, Set, List, Tuple, Optional, FrozenSet

EPSILON = None

TOKEN_SPECS = [
    ("SPACE", "[ \\t\\n]+"),

    ("KW_IF", "if"),
    ("KW_THEN", "then"),
    ("KW_ELSE", "else"),
    ("KW_WHILE", "while"),
    ("KW_RETURN", "return"),
    ("KW_FOR", "for"),
    ("KW_BREAK", "break"),
    ("KW_CONTINUE", "continue"),
    ("KW_INT", "int"),
    ("KW_FLOAT", "float"),

    ("ID", "[A-Za-z][A-Za-z0-9_]*"),
    ("NUM", "[0-9]+(\\.[0-9]+)?"),

    ("EQ", "=="),
    ("NE", "!="),
    ("LE", "<="),
    ("GE", ">="),
    ("ASSIGN", "="),
    ("LT", "<"),
    ("GT", ">"),
    ("OP_PLUS", "\\+"),
    ("OP_MINUS", "-"),
    ("OP_MUL", "\\*"),
    ("OP_DIV", "/"),

    ("LPAREN", "\\("),
    ("RPAREN", "\\)"),
    ("LBRACE", "\\{"),
    ("RBRACE", "\\}"),
    ("SEMI", ";"),
    ("COMMA", ","),
]

# Represents a single regex token (type + optional value)
@dataclass
class RegexToken:
    kind: str
    value: Optional[object] = None
    

# Converts escape characters like \n and \t to their actual values
def expand_escape(ch: str) -> str:
    if ch == "n":
        return "\n"
    if ch == "t":
        return "\t"
    if ch == "r":
        return "\r"
    return ch


def tokenize_regex(pattern: str) -> List[RegexToken]:
    tokens = []
    i = 0

    while i < len(pattern):
        c = pattern[i]

        # handle escape sequences like \n, \t, \+
        if c == "\\":
            if i + 1 >= len(pattern):
                raise ValueError("Invalid escape at end of regex")
            tokens.append(RegexToken("LITERAL", expand_escape(pattern[i + 1])))
            i += 2  # skip '\' and the escaped character

        # handle character class [ ... ]
        elif c == "[":
            i += 1
            chars = set()

            while i < len(pattern) and pattern[i] != "]":
                 # Escape inside character class
                if pattern[i] == "\\":
                    if i + 1 >= len(pattern):
                        raise ValueError("Invalid escape in character class")
                    chars.add(expand_escape(pattern[i + 1]))
                    i += 2  #skip '\' and the escaped character
              
                # Handle ranges like a-z or 0-9
                elif i + 2 < len(pattern) and pattern[i + 1] == "-" and pattern[i + 2] != "]":
                    start = pattern[i]
                    end = pattern[i + 2]
                    if ord(start) > ord(end):
                        raise ValueError("Invalid character range")
                    for code in range(ord(start), ord(end) + 1):
                        chars.add(chr(code)) #Add all characters in range
                    i += 3

                else:
                    chars.add(pattern[i])  #Add normal character
                    i += 1

            if i >= len(pattern) or pattern[i] != "]":
                raise ValueError("Unclosed character class")

            tokens.append(RegexToken("CLASS", chars))
            i += 1 # Skip ']'

        # Handle grouping
        elif c == "(":
            tokens.append(RegexToken("LPAREN"))
            i += 1

        elif c == ")":
            tokens.append(RegexToken("RPAREN"))
            i += 1
        
        # Handle union (OR)
        elif c == "|":
            tokens.append(RegexToken("UNION"))
            i += 1

        # Handle repetition operators
        elif c == "*":
            tokens.append(RegexToken("STAR"))
            i += 1
        elif c == "+":
            tokens.append(RegexToken("PLUS"))
            i += 1
        elif c == "?":
            tokens.append(RegexToken("OPTIONAL"))
            i += 1


        # Any other character is treated as a literal
        else:
            tokens.append(RegexToken("LITERAL", c))
            i += 1

    # Insert explicit CONCAT operators between adjacent tokens
    return add_concat(tokens)

# Decide if token can end an expression
def is_operand_end(tok: RegexToken) -> bool:
    return tok.kind in {"LITERAL", "CLASS", "RPAREN", "STAR", "PLUS", "OPTIONAL"}

# Decide if token can start an expression
def is_operand_start(tok: RegexToken) -> bool:
    return tok.kind in {"LITERAL", "CLASS", "LPAREN"}

# Add explicit CONCAT between tokens where implicit concatenation exists
def add_concat(tokens: List[RegexToken]) -> List[RegexToken]:
    result = []

    for i, tok in enumerate(tokens):
        # Add CONCAT if previous token can end and current can start
        if i > 0 and is_operand_end(tokens[i - 1]) and is_operand_start(tok):
            result.append(RegexToken("CONCAT"))
        result.append(tok)

    return result

# Defines operator precedence (CONCAT has higher priority than UNION)
PRECEDENCE = {
    "UNION": 1,
    "CONCAT": 2,
}


def to_postfix(tokens: List[RegexToken]) -> List[RegexToken]:
    output = []
    stack = []

    for tok in tokens:

        # Operands and postfix operators go directly to output
        if tok.kind in {"LITERAL", "CLASS", "STAR", "PLUS", "OPTIONAL"}:
            output.append(tok)

        # push '(' to stack to control grouping
        elif tok.kind == "LPAREN":
            stack.append(tok)

        # When ')' is found, pop operators until '(' and remove it
        elif tok.kind == "RPAREN":
            while stack and stack[-1].kind != "LPAREN":
                output.append(stack.pop())

            if not stack:
                raise ValueError("Mismatched parentheses")

            stack.pop()

        # Handle operators based on precedence (higher precedence first)
        elif tok.kind in PRECEDENCE:
            while (
                stack
                and stack[-1].kind != "LPAREN"
                and PRECEDENCE.get(stack[-1].kind, 0) >= PRECEDENCE[tok.kind]
            ):
                # Move operator from stack to output
                output.append(stack.pop())
 
            # Push current operator to stack
            stack.append(tok)

        else:
            raise ValueError(f"Unknown regex token: {tok.kind}")

    # After processing all tokens, handle remaining operators in stack
    while stack:
        # If '(' is still in stack, parentheses are mismatched
        if stack[-1].kind == "LPAREN":
            raise ValueError("Mismatched parentheses")
        
        # Move remaining operators to output
        output.append(stack.pop())


    # Return final postfix expression
    return output


@dataclass
class NFA:
    # Represents one NFA with its start state, accept state, transitions, and states
    start: int
    accept: int
    transitions: dict = field(default_factory=dict)
    states: set = field(default_factory=set)


class StateFactory:
    # Generates unique state numbers
    def __init__(self):
        self.next_id = 0

    def new(self):
        state = self.next_id
        self.next_id += 1
        return state



def add_transition(transitions, src, symbol, dst):
    # Adds a transition from source state to destination state
    if src not in transitions:
        transitions[src] = {}

    if symbol not in transitions[src]:
        transitions[src][symbol] = set()

    transitions[src][symbol].add(dst)


def literal_nfa(ch: str, sf: StateFactory) -> NFA:
    # Builds an NFA for a single character
    start = sf.new()
    accept = sf.new()
    transitions = {}
    add_transition(transitions, start, ch, accept)
    return NFA(start, accept, transitions, {start, accept})


def class_nfa(chars: Set[str], sf: StateFactory):
    # Builds an NFA for a character class, such as [a-z] or [0-9]
    start = sf.new()
    accept = sf.new()
    transitions = {}

    for ch in chars:
        add_transition(transitions, start, ch, accept)

    return NFA(start, accept, transitions, {start, accept})


def merge_transitions(*dicts):
    # Merges transition tables from multiple NFAs
    merged = {}

    for transitions in dicts:
        for src, symbol_map in transitions.items():
            for symbol, destinations in symbol_map.items():
                for dst in destinations:
                    add_transition(merged, src, symbol, dst)

    return merged



def concat_nfa(nfa1, nfa2):
    # Combines two NFAs in sequence
    transitions = merge_transitions(nfa1.transitions, nfa2.transitions)
    add_transition(transitions, nfa1.accept, EPSILON, nfa2.start)
    return NFA(nfa1.start, nfa2.accept, transitions, nfa1.states | nfa2.states)

def union_nfa(nfa1, nfa2, sf):
    # Combines two NFAs using OR
    start = sf.new()
    accept = sf.new()
    transitions = merge_transitions(nfa1.transitions, nfa2.transitions)

    add_transition(transitions, start, EPSILON, nfa1.start)
    add_transition(transitions, start, EPSILON, nfa2.start)
    add_transition(transitions, nfa1.accept, EPSILON, accept)
    add_transition(transitions, nfa2.accept, EPSILON, accept)

    return NFA(start, accept, transitions, nfa1.states | nfa2.states | {start, accept})


def star_nfa(nfa, sf):
    # Applies Kleene star: zero or more repetitions
    start = sf.new()
    accept = sf.new()
    transitions = merge_transitions(nfa.transitions)

    add_transition(transitions, start, EPSILON, nfa.start)
    add_transition(transitions, start, EPSILON, accept)
    add_transition(transitions, nfa.accept, EPSILON, nfa.start)
    add_transition(transitions, nfa.accept, EPSILON, accept)

    return NFA(start, accept, transitions, nfa.states | {start, accept})


def plus_nfa(nfa, sf):
    # Applies plus: one or more repetitions
    start = sf.new()
    accept = sf.new()
    transitions = merge_transitions(nfa.transitions)

    add_transition(transitions, start, EPSILON, nfa.start)
    add_transition(transitions, nfa.accept, EPSILON, nfa.start)
    add_transition(transitions, nfa.accept, EPSILON, accept)

    return NFA(start, accept, transitions, nfa.states | {start, accept})


def optional_nfa(nfa, sf):
    # Applies optional: zero or one occurrence
    start = sf.new()
    accept = sf.new()
    transitions = merge_transitions(nfa.transitions)

    add_transition(transitions, start, EPSILON, nfa.start)
    add_transition(transitions, start, EPSILON, accept)
    add_transition(transitions, nfa.accept, EPSILON, accept)

    return NFA(start, accept, transitions, nfa.states | {start, accept})




def regex_to_nfa(pattern, sf):
    # Converts a regex pattern into an NFA using postfix tokens
    tokens = tokenize_regex(pattern)
    postfix = to_postfix(tokens)
    stack = []

    for tok in postfix:
        if tok.kind == "LITERAL":
            stack.append(literal_nfa(tok.value, sf))

        elif tok.kind == "CLASS":
            stack.append(class_nfa(tok.value, sf))

        elif tok.kind == "CONCAT":
            nfa2 = stack.pop()
            nfa1 = stack.pop()
            stack.append(concat_nfa(nfa1, nfa2))

        elif tok.kind == "UNION":
            nfa2 = stack.pop()
            nfa1 = stack.pop()
            stack.append(union_nfa(nfa1, nfa2, sf))

        elif tok.kind == "STAR":
            stack.append(star_nfa(stack.pop(), sf))

        elif tok.kind == "PLUS":
            stack.append(plus_nfa(stack.pop(), sf))

        elif tok.kind == "OPTIONAL":
            stack.append(optional_nfa(stack.pop(), sf))

        else:
            raise ValueError(f"Unsupported postfix token: {tok.kind}")

    if len(stack) != 1:
        raise ValueError(f"Invalid regex: {pattern}")

    return stack[0]


@dataclass
class CombinedNFA:
        # Represents the final NFA after combining all token NFAs
    start: int
    transitions: dict
    states: set
    accept_info: dict



def build_combined_nfa(specs):
    # Builds one combined NFA for all token specifications
    sf = StateFactory()
    start = sf.new()
    transitions = {}
    states = {start}
    accept_info = {}

    for priority, (token_name, pattern) in enumerate(specs):
        token_nfa = regex_to_nfa(pattern, sf)
        transitions = merge_transitions(transitions, token_nfa.transitions)
        add_transition(transitions, start, EPSILON, token_nfa.start)

        states = states | token_nfa.states
        accept_info[token_nfa.accept] = (token_name, priority)

    return CombinedNFA(start, transitions, states, accept_info)


def alphabet_of(nfa: CombinedNFA) -> Set[str]:
    alphabet = set()

    for symbol_map in nfa.transitions.values():
        for symbol in symbol_map:
            if symbol is not EPSILON:
                alphabet.add(symbol)

    return alphabet


def epsilon_closure(states: Set[int], transitions) -> Set[int]:
    closure = set(states)
    stack = list(states)

    while stack:
        state = stack.pop()

        for next_state in transitions.get(state, {}).get(EPSILON, set()):
            if next_state not in closure:
                closure.add(next_state)
                stack.append(next_state)

    return closure


def move(states: Set[int], symbol: str, transitions) -> Set[int]:
    result = set()

    for state in states:
        result |= transitions.get(state, {}).get(symbol, set())

    return result


@dataclass
class DFA:
    start: int
    transitions: Dict[int, Dict[str, int]]
    accepting: Dict[int, Tuple[str, int]]


def nfa_to_dfa(nfa: CombinedNFA) -> DFA:
    alphabet = alphabet_of(nfa)
    start_set = frozenset(epsilon_closure({nfa.start}, nfa.transitions))

    dfa_state_ids = {start_set: 0}
    unmarked = [start_set]
    dfa_transitions = {}
    dfa_accepting = {}

    def get_accept_info(state_set: FrozenSet[int]):
        candidates = [
            nfa.accept_info[state]
            for state in state_set
            if state in nfa.accept_info
        ]

        if not candidates:
            return None

        return min(candidates, key=lambda item: item[1])

    start_accept_info = get_accept_info(start_set)
    if start_accept_info:
        dfa_accepting[0] = start_accept_info

    while unmarked:
        current_set = unmarked.pop()
        current_id = dfa_state_ids[current_set]
        dfa_transitions.setdefault(current_id, {})

        for symbol in alphabet:
            target_set = epsilon_closure(
                move(set(current_set), symbol, nfa.transitions),
                nfa.transitions
            )

            if not target_set:
                continue

            frozen_target = frozenset(target_set)

            if frozen_target not in dfa_state_ids:
                new_id = len(dfa_state_ids)
                dfa_state_ids[frozen_target] = new_id
                unmarked.append(frozen_target)

                accept_info = get_accept_info(frozen_target)
                if accept_info:
                    dfa_accepting[new_id] = accept_info

            dfa_transitions[current_id][symbol] = dfa_state_ids[frozen_target]

    return DFA(0, dfa_transitions, dfa_accepting)


class Lexer:
    def __init__(self, token_specs):
        combined_nfa = build_combined_nfa(token_specs)
        self.dfa = nfa_to_dfa(combined_nfa)

    def tokenize(self, text: str):
        index = 0
        line = 1
        column = 1
        output = []

        while index < len(text):
            state = self.dfa.start
            lookahead = index
            last_accept = None

            while lookahead < len(text):
                char = text[lookahead]
                next_state = self.dfa.transitions.get(state, {}).get(char)

                if next_state is None:
                    break

                state = next_state
                lookahead += 1

                if state in self.dfa.accepting:
                    token_name, _priority = self.dfa.accepting[state]
                    last_accept = (lookahead, token_name)

            if last_accept is None:
                bad_char = text[index]
                printable = "\\n" if bad_char == "\n" else "\\t" if bad_char == "\t" else bad_char
                print(f"{'Lexeme':<15} {'Token':<12} Position")
                print("-" * 45)
                print(f"Lexing Error: unexpected '{printable}' Line {line}, col {column}")
                return None

            end_index, token_name = last_accept
            lexeme = text[index:end_index]
            start_line = line
            start_column = column

            for char in lexeme:
                if char == "\n":
                    line += 1
                    column = 1
                else:
                    column += 1

            if token_name != "SPACE":
                output.append((lexeme, token_name, start_line, start_column))

            index = end_index

        return output

    def print_tokens(self, text: str):
        tokens = self.tokenize(text)

        if tokens is None:
            return

        print(f"{'Lexeme':<15} {'Token':<12} Position")
        print("-" * 45)

        for lexeme, token_name, line, column in tokens:
            printable = lexeme.replace("\n", "\\n").replace("\t", "\\t")
            print(f"{repr(printable):<15} {token_name:<12} Line {line}, col {column}")

        print("Lexing Completed")


def main():
    lexer = Lexer(TOKEN_SPECS)

    while True:
        print("Enter source code (empty line to analyze, -1 to stop):")

        lines = []

        while True:
            line = input()

            if line == "-1":
                print("Program stopped")
                return

            if line == "":
                if len(lines) == 0:
                    lines.append(line)
                    continue
                break

            lines.append(line)

        source_code = "\n".join(lines)

        lexer.print_tokens(source_code)
        print()


if __name__ == "__main__":
    main()
