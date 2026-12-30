import re
import sys

TOKEN_SPEC = [
    ('COMMENT',    r'#[^#\n]*#'),
    ('LINE_COM',   r'#.*'),
    ('NUMBER',     r'\d+(\.\d+)?'),
    ('STRING',     r'"[^"]*"'),
    ('AT',         r'@'),
    ('DEFINE',     r'\bdefine\b'),
    ('CLASS',      r'\bclass\b'),
    ('BELONGSTO',  r'\bbelongsto\b'),
    ('SHARED',     r'\bshared\b'),
    ('COUNTERADD', r'\bcounteradd\b'),
    ('PASS',       r'\bpass\b'),
    ('END',        r'\bend\b'),
    ('SHOW',       r'\bshow\b'),
    ('ASK',        r'\bask\b'),
    ('RETURN',     r'\breturn\b'),
    ('BREAK',      r'\bbreak\b'),
    ('CONTINUE',   r'\bcontinue\b'),
    ('IF',         r'\bif\b'),
    ('ELIF',       r'\belif\b'),
    ('ELSE',       r'\belse\b'),
    ('TRY',        r'\btry\b'),
    ('CATCH',      r'\bcatch\b'),
    ('IN',         r'\bin\b'),
    ('INT_TYPE',   r'\bint\b'),
    ('AND',        r'\band\b'),
    ('OR',         r'\bor\b'),
    ('NOT',        r'\bnot\b'),
    ('TRUE',       r'\btrue\b'),
    ('FALSE',      r'\bfalse\b'),
    ('R_LOOP',     r'\br\b'),
    ('ID',         r'[a-zA-Z_][a-zA-Z0-9_]*'),
    ('EQ',         r'=='),
    ('NEQ',        r'!='),
    ('LTE',        r'<='),
    ('GTE',        r'>='),
    ('DOT',        r'\.'),
    ('LANGLE',     r'<'),
    ('RANGLE',     r'>'),
    ('LBRACE',     r'\{'),
    ('RBRACE',     r'\}'),
    ('LPAREN',     r'\('),
    ('RPAREN',     r'\)'),
    ('LBRACK',     r'\['),
    ('RBRACK',     r'\]'),
    ('COLON',      r':'),
    ('COMMA',      r','),
    ('OP',         r'[+\-*/=!]'),
    ('NEWLINE',    r'\n'),
    ('SKIP',       r'[ \t]+'),
]

def tokenize(code):
    tokens = []
    regex = re.compile('|'.join(f'(?P<{n}>{p})' for n, p in TOKEN_SPEC))
    pos = 0
    while pos < len(code):
        match = regex.match(code, pos)
        if match is None:
            raise SyntaxError(f"Unexpected character {code[pos]!r} at position {pos}")
        k, v = match.lastgroup, match.group()
        pos = match.end()
        if k in ('SKIP', 'COMMENT', 'LINE_COM', 'NEWLINE'):
            continue
        if k == 'NUMBER':
            v = float(v) if '.' in v else int(v)
        elif k == 'STRING':
            v = v[1:-1]
        tokens.append((k, v))
    return tokens

class Parser:
    def __init__(self, tokens):
        self.tokens, self.pos = tokens, 0

    def peek(self, off=0):
        idx = self.pos + off
        return self.tokens[idx] if idx < len(self.tokens) else (None, None)

    def eat(self, exp=None):
        tok = self.peek()
        if exp and tok[0] != exp:
            raise SyntaxError(f"Expected {exp}, got {tok}")
        self.pos += 1
        return tok

    def parse(self):
        stmts = []
        while self.peek()[0] is not None:
            stmts.append(self.statement())
        return stmts

    def block(self, stops=('END',)):
        stmts = []
        while self.peek()[0] not in (*stops, None):
            stmts.append(self.statement())
        return stmts

    def statement(self):
        k, _ = self.peek()
        if k == 'BREAK': self.eat('BREAK'); return ('break',)
        if k == 'CONTINUE': self.eat('CONTINUE'); return ('continue',)
        if k == 'PASS': self.eat('PASS'); return ('pass',)
        if k == 'RETURN': self.eat('RETURN'); return ('return', self.logic_or())
        if k == 'IF': return self.parse_if()
        if k == 'TRY': return self.parse_try()
        if k == 'AT':
            self.eat('AT'); self.eat('BELONGSTO'); self.eat('LANGLE')
            parent = self.eat('ID')[1]; self.eat('RANGLE')
            return self.parse_class(parent)
        if k == 'CLASS': return self.parse_class(None)
        if k in ('SHARED', 'COUNTERADD'):
            is_shared = (k == 'SHARED')
            if is_shared:
                self.eat('SHARED')
            self.eat('COUNTERADD')
            return ('counteradd', self.eat('STRING')[1].replace('-', '_'), is_shared)
        if k == 'SHOW':
            self.eat('SHOW'); self.eat('LPAREN')
            args = []
            if self.peek()[0] != 'RPAREN':
                args.append(self.logic_or())
                while self.peek()[0] == 'COMMA':
                    self.eat('COMMA'); args.append(self.logic_or())
            self.eat('RPAREN')
            return ('show', args)
        if k == 'R_LOOP':
            self.eat('R_LOOP'); var = self.eat('ID')[1]; self.eat('IN')
            it = self.parse_angle_list() if self.peek()[0] == 'LANGLE' else self.atom()
            self.eat('COLON')
            body = self.block(); self.eat('END')
            return ('repeat', var, it, body)
        if k == 'DEFINE':
            return self.parse_define()
        if k == 'ID' and self.peek(1)[0] == 'LBRACK':
            save_pos = self.pos
            target = self.atom()
            if self.peek() == ('OP', '=') and target[0] == 'index':
                self.eat('OP')
                return ('set_index', target[1], target[2], self.logic_or())
            self.pos = save_pos
        if k == 'ID' and self.peek(1)[0] == 'DOT':
            if self.peek(3)[0] == 'LPAREN':
                return ('expr', self.atom())
            obj = self.eat('ID')[1]; self.eat('DOT'); prop = self.eat('ID')[1]
            if self.peek() == ('OP', '='):
                self.eat('OP'); val = self.logic_or()
                if self.peek()[0] == 'COLON': self.eat('COLON'); self.eat('INT_TYPE')
                return ('set_prop', obj, prop, val)
            if self.peek() == ('OP', '+') and self.peek(1) == ('OP', '='):
                self.eat('OP'); self.eat('OP')
                return ('inc_prop', obj, prop, self.logic_or())
        if k == 'ID' and self.peek(1) == ('OP', '='):
            var = self.eat('ID')[1]; self.eat('OP')
            return ('assign', var, self.logic_or())
        if k == 'ID' and self.peek(1) == ('OP', '+') and self.peek(2) == ('OP', '='):
            var = self.eat('ID')[1]; self.eat('OP'); self.eat('OP')
            return ('inc_var', var, self.logic_or())
        return ('expr', self.logic_or())
    def parse_define(self):
        self.eat('DEFINE'); self.eat('LBRACE'); name = self.eat('ID')[1]
        args = []
        while self.peek()[0] == 'COMMA':
            self.eat('COMMA'); args.append(self.eat('ID')[1])
        self.eat('RBRACE'); self.eat('COLON')
        body = self.block(); self.eat('END')
        return ('define', name, args, body)

    def parse_if(self):
        self.eat('IF'); branches = []
        c = self.logic_or(); self.eat('COLON')
        branches.append((c, self.block(('ELIF', 'ELSE', 'END'))))
        while self.peek()[0] == 'ELIF':
            self.eat('ELIF'); ec = self.logic_or(); self.eat('COLON')
            branches.append((ec, self.block(('ELIF', 'ELSE', 'END'))))
        else_body = []
        if self.peek()[0] == 'ELSE':
            self.eat('ELSE'); self.eat('COLON'); else_body = self.block(('END',))
        self.eat('END')
        return ('if_chain', branches, else_body)

    def parse_try(self):
        self.eat('TRY'); self.eat('COLON')
        try_body = self.block(('CATCH',))
        self.eat('CATCH')
        err_var = self.eat('ID')[1] if self.peek()[0] == 'ID' else None
        self.eat('COLON')
        catch_body = self.block(('END',))
        self.eat('END')
        return ('try_catch', try_body, err_var, catch_body)

    def parse_class(self, parent):
        self.eat('CLASS'); name = self.eat('ID')[1]; self.eat('LPAREN')
        params = []
        if self.peek()[0] != 'RPAREN':
            params.append(self.eat('ID')[1])
            while self.peek()[0] == 'COMMA': self.eat('COMMA'); params.append(self.eat('ID')[1])
        self.eat('RPAREN'); self.eat('COLON')
        body = self.block(); self.eat('END')
        return ('class', name, parent, params, body)

    def parse_angle_list(self):
        self.eat('LANGLE'); items = []
        if self.peek()[0] != 'RANGLE':
            items.append(self.parse_angle_list() if self.peek()[0] == 'LANGLE' else self.logic_or())
            while self.peek()[0] == 'COMMA':
                self.eat('COMMA')
                if self.peek()[0] == 'RANGLE': break
                items.append(self.parse_angle_list() if self.peek()[0] == 'LANGLE' else self.logic_or())
        self.eat('RANGLE')
        return ('list', items)

    def logic_or(self):
        left = self.logic_and()
        while self.peek()[0] == 'OR':
            self.eat('OR'); left = ('logic', 'or', left, self.logic_and())
        return left

    def logic_and(self):
        left = self.logic_not()
        while self.peek()[0] == 'AND':
            self.eat('AND'); left = ('logic', 'and', left, self.logic_not())
        return left

    def logic_not(self):
        if self.peek()[0] == 'NOT':
            self.eat('NOT'); return ('not', self.logic_not())
        return self.comparison()

    def comparison(self):
        left = self.expr()
        op = self.peek()[0]
        rhs_starters = ('NUMBER', 'STRING', 'TRUE', 'FALSE', 'LANGLE', 'ASK',
                        'ID', 'LPAREN', 'NOT')
        has_rhs = self.peek(1)[0] in rhs_starters or self.peek(1) == ('OP', '-')
        if op in ('EQ', 'NEQ', 'LTE', 'GTE', 'LANGLE', 'RANGLE') and has_rhs:
            return ('cmp', self.eat()[1], left, self.expr())
        return left




    def expr(self):
        left = self.term()
        while self.peek()[0] == 'OP' and self.peek()[1] in ('+', '-'):
            left = ('binop', self.eat('OP')[1], left, self.term())
        return left

    def term(self):
        left = self.atom()
        while self.peek()[0] == 'OP' and self.peek()[1] in ('*', '/'):
            left = ('binop', self.eat('OP')[1], left, self.atom())
        return left

    def atom(self):
        k, _ = self.peek()
        if k == 'OP' and self.peek()[1] == '-':
            self.eat('OP')
            node = ('neg', self.atom())
        elif k in ('NUMBER', 'STRING'): node = ('lit', self.eat()[1])
        elif k == 'TRUE': self.eat('TRUE'); node = ('lit', True)
        elif k == 'FALSE': self.eat('FALSE'); node = ('lit', False)
        elif k == 'LANGLE': node = self.parse_angle_list()
        elif k == 'ASK':
            self.eat('ASK'); self.eat('LPAREN')
            prompt = self.logic_or() if self.peek()[0] != 'RPAREN' else ('lit', '')
            self.eat('RPAREN')
            node = ('ask', prompt)
        elif k == 'ID':
            name = self.eat('ID')[1]
            if self.peek()[0] == 'LPAREN':
                self.eat('LPAREN'); args = []
                if self.peek()[0] != 'RPAREN':
                    args.append(self.logic_or())
                    while self.peek()[0] == 'COMMA': self.eat('COMMA'); args.append(self.logic_or())
                self.eat('RPAREN')
                node = ('call', name, args)
            else:
                node = ('var', name)
        elif k == 'LPAREN':
            self.eat('LPAREN'); node = self.logic_or(); self.eat('RPAREN')
        else:
            raise SyntaxError(f"Unexpected token: {self.peek()}")

        while self.peek()[0] in ('LBRACK', 'DOT'):
            if self.peek()[0] == 'LBRACK':
                self.eat('LBRACK'); idx = self.logic_or(); self.eat('RBRACK')
                node = ('index', node, idx)
            elif self.peek()[0] == 'DOT':
                self.eat('DOT'); member = self.eat('ID')[1]
                if self.peek()[0] == 'LPAREN':
                    self.eat('LPAREN'); args = []
                    if self.peek()[0] != 'RPAREN':
                        args.append(self.logic_or())
                        while self.peek()[0] == 'COMMA': self.eat('COMMA'); args.append(self.logic_or())
                    self.eat('RPAREN')
                    node = ('method_call', node, member, args)
                else:
                    node = ('get_prop', node, member)
        return node

class Counter:
    def __init__(self, name, owner):
        self.name, self.owner, self.value = name, owner, 0
    def add(self, amt):
        self.value += amt
        if self.owner and self.owner.parent_instance:
            for pc in self.owner.parent_instance.counters.values(): pc.add(amt)
    def __repr__(self): return str(self.value)

class CustomInstance:
    def __init__(self, name, parent=None):
        self.class_name, self.parent_instance = name, parent
        self.fields, self.counters, self.methods = {}, {}, {}
    def get(self, k):
        return self.counters[k] if k in self.counters else self.fields[k]

class ReturnSignal(Exception):
    def __init__(self, val): self.value = val
class BreakSignal(Exception): pass
class ContinueSignal(Exception): pass
class Interpreter:
    def __init__(self):
        self.globals, self.functions, self.classes, self.latest = {}, {}, {}, {}

    def run(self, stmts, env=None, inst=None):
        env = self.globals if env is None else env
        for s in stmts: self.exec_stmt(s, env, inst)

    def exec_stmt(self, s, env, inst):
        k = s[0]
        if k == 'pass': return
        elif k == 'break': raise BreakSignal()
        elif k == 'continue': raise ContinueSignal()
        elif k == 'if_chain':
            for cond, body in s[1]:
                if self.eval_expr(cond, env, inst): self.run(body, env, inst); return
            if s[2]: self.run(s[2], env, inst)
        elif k == 'try_catch':
            try: self.run(s[1], env, inst)
            except (ReturnSignal, BreakSignal, ContinueSignal): raise
            except Exception as err:
                if s[2]: env[s[2]] = str(err)
                self.run(s[3], env, inst)
        elif k == 'show':
            print("".join(str(self.eval_expr(a, env, inst)) for a in s[1]))
        elif k == 'assign': env[s[1]] = self.eval_expr(s[2], env, inst)
        elif k == 'set_index':
            self.eval_expr(s[1], env, inst)[self.eval_expr(s[2], env, inst)] = self.eval_expr(s[3], env, inst)
        elif k == 'inc_var':
            t, amt = env[s[1]], self.eval_expr(s[2], env, inst)
            if isinstance(t, Counter): t.add(amt)
            else: env[s[1]] = t + amt
        elif k == 'repeat':
            for item in self.eval_expr(s[2], env, inst):
                env[s[1]] = item
                try: self.run(s[3], env, inst)
                except ContinueSignal: continue
                except BreakSignal: break
        elif k == 'define':
            if inst is not None: inst.methods[s[1]] = (s[2], s[3])
            else: self.functions[s[1]] = (s[2], s[3])
        elif k == 'return': raise ReturnSignal(self.eval_expr(s[1], env, inst))
        elif k == 'class':
            self.classes[s[1]] = {
                'parent': s[2],
                'params': s[3],
                'body': s[4],
                'shared_counters': {}
            }
        elif k == 'counteradd':
            cname, is_shared = s[1], (s[2] if len(s) > 2 else False)
            if is_shared:
                cls_shared = self.classes[inst.class_name]['shared_counters']
                if cname not in cls_shared:
                    cls_shared[cname] = Counter(cname, inst)
                c = cls_shared[cname]
            else:
                c = Counter(cname, inst)
            inst.counters[cname] = c
            env[cname] = c
        elif k == 'set_prop':
            val, t = self.eval_expr(s[3], env, inst), env[s[1]]
            if isinstance(t, Counter) and s[2] == 'initial_point': t.value = val
            elif isinstance(t, CustomInstance): t.fields[s[2]] = val
        elif k == 'inc_prop':
            amt, t = self.eval_expr(s[3], env, inst), env[s[1]]
            if isinstance(t, CustomInstance):
                p = t.get(s[2])
                if isinstance(p, Counter): p.add(amt)
                else: t.fields[s[2]] += amt

        elif k == 'expr':
            self.eval_expr(s[1], env, inst)


    def eval_expr(self, n, env, inst):
        k = n[0]
        if k == 'lit':
            return n[1]
        if k == 'neg':
            return -self.eval_expr(n[1], env, inst)
        if k == 'list':
            return [self.eval_expr(x, env, inst) for x in n[1]]
        if k == 'ask':
            ans = input(str(self.eval_expr(n[1], env, inst)))
            try:
                return int(ans)
            except ValueError:
                try:
                    return float(ans)
                except ValueError:
                    return ans
        if k == 'var':
            if inst and n[1] in inst.counters:
                return inst.counters[n[1]]
            if n[1] not in env:
                raise NameError(f"Variable '{n[1]}' is not defined")
            return env[n[1]]
        if k == 'index':
            return self.eval_expr(n[1], env, inst)[self.eval_expr(n[2], env, inst)]
        if k == 'get_prop':
            if n[1][0] == 'var' and n[1][1] in self.classes:
                return self.classes[n[1][1]]['shared_counters'][n[2]]
            return self.eval_expr(n[1], env, inst).get(n[2])    
        if k == 'not':
            return not self.eval_expr(n[1], env, inst)
        if k == 'logic':
            left = self.eval_expr(n[2], env, inst)
            if n[1] == 'and':
                return left and self.eval_expr(n[3], env, inst)
            if n[1] == 'or':
                return left or self.eval_expr(n[3], env, inst)
        if k == 'cmp':
            op = n[1]
            left = self.eval_expr(n[2], env, inst)
            right = self.eval_expr(n[3], env, inst)
            if op == '==': return left == right
            if op == '!=': return left != right
            if op == '<': return left < right
            if op == '>': return left > right
            if op == '<=': return left <= right
            if op == '>=': return left >= right
            raise SyntaxError(f"Unknown comparison operator: {op}")
        if k == 'binop':
            op = n[1]
            left = self.eval_expr(n[2], env, inst)
            right = self.eval_expr(n[3], env, inst)
            if op == '+': return left + right
            if op == '-': return left - right
            if op == '*': return left * right
            if op == '/': return left / right
            raise SyntaxError(f"Unknown arithmetic operator: {op}")
        if k == 'method_call':
            obj = self.eval_expr(n[1], env, inst)
            mname, arg_exprs = n[2], n[3]
            if isinstance(obj, list):
                if mname == 'append':
                    obj.append(self.eval_expr(arg_exprs[0], env, inst))
                    return None
                if mname == 'pop':
                    return obj.pop()
                if mname == 'len':
                    return len(obj)
            m_args, m_body = obj.methods[mname]
            params = [x for x in m_args if x != 'self']
            if len(arg_exprs) != len(params):
                raise TypeError(f"Method '{mname}' expects {len(params)} argument(s), got {len(arg_exprs)}")
            lenv = {**self.globals, 'self': obj, **obj.counters}
            for p, a in zip(params, arg_exprs):
                lenv[p] = self.eval_expr(a, env, inst)
            try:
                self.run(m_body, lenv, obj)
            except ReturnSignal as ret:
                return ret.value
        if k == 'call':
            name, arg_exprs = n[1], n[2]
            if name in self.classes:
                ci = self.classes[name]
                ni = CustomInstance(name, self.latest.get(ci['parent']))
                self.latest[name] = ni
                lenv = {**self.globals, 'self': ni}
                params = [x for x in ci['params'] if x != 'self']
                if len(arg_exprs) != len(params):
                    raise TypeError(f"Class '{name}' expects {len(params)} argument(s), got {len(arg_exprs)}")
                for p, a in zip(params, arg_exprs):
                    lenv[p] = self.eval_expr(a, env, inst)
                self.run(ci['body'], lenv, ni)
                return ni
            if name not in self.functions:
                raise NameError(f"Function '{name}' is not defined")
            anames, body = self.functions[name]
            if len(arg_exprs) != len(anames):
                raise TypeError(f"Function '{name}' expects {len(anames)} argument(s), got {len(arg_exprs)}")
            lenv = self.globals.copy()
            for an, ae in zip(anames, arg_exprs):
                lenv[an] = self.eval_expr(ae, env, inst)
            try:
                self.run(body, lenv, inst)
            except ReturnSignal as ret:
                return ret.value
class Compiler:
    def __init__(self):
        self.lines = []
        self.indent = 0
        self.class_parents = {}

    def emit(self, text):
        self.lines.append("    " * self.indent + text)

    def compile(self, stmts):
        self.lines = [
            "# Compiled from Tether (.tth) to Python",
            "class _TetherCounter:",
            "    def __init__(self, owner=None, val=0):",
            "        self.owner, self.value = owner, val",
            "    def add(self, amt):",
            "        self.value += amt",
            "        if self.owner and getattr(self.owner, '_parent', None):",
            "            for c in self.owner._parent._counters.values(): c.add(amt)",
            "    def __repr__(self): return str(self.value)",
            "",
            "def _tether_ask(prompt=''):",
            "    ans = input(str(prompt))",
            "    try: return int(ans)",
            "    except ValueError:",
            "        try: return float(ans)",
            "        except ValueError: return ans",
            "",
            "_latest_instances = {}",
            ""
        ]
        for s in stmts:
            self.comp_stmt(s)
        return "\n".join(self.lines)

    def comp_stmt(self, s, in_class=False):
        k = s[0]
        if k == 'pass':
            self.emit("pass")
        elif k == 'break':
            self.emit("break")
        elif k == 'continue':
            self.emit("continue")
        elif k == 'return':
            self.emit(f"return {self.comp_expr(s[1])}")
        elif k == 'show':
            args = ", ".join(f"str({self.comp_expr(a)})" for a in s[1])
            self.emit(f"print(''.join([{args}]))" if args else "print()")
        elif k == 'assign':
            self.emit(f"{s[1]} = {self.comp_expr(s[2])}")
        elif k == 'set_index':
            self.emit(f"{self.comp_expr(s[1])}[{self.comp_expr(s[2])}] = {self.comp_expr(s[3])}")
        elif k == 'inc_var':
            t, amt = s[1], self.comp_expr(s[2])
            self.emit(f"{t}.add({amt}) if isinstance({t}, _TetherCounter) else None")
            self.emit(f"if not isinstance({t}, _TetherCounter): {t} += {amt}")
        elif k == 'if_chain':
            for i, (cond, body) in enumerate(s[1]):
                kw = "if" if i == 0 else "elif"
                self.emit(f"{kw} {self.comp_expr(cond)}:")
                self.indent += 1
                for b in body: self.comp_stmt(b, in_class)
                if not body: self.emit("pass")
                self.indent -= 1
            if s[2]:
                self.emit("else:")
                self.indent += 1
                for b in s[2]: self.comp_stmt(b, in_class)
                self.indent -= 1
        elif k == 'try_catch':
            self.emit("try:")
            self.indent += 1
            for b in s[1]: self.comp_stmt(b, in_class)
            if not s[1]: self.emit("pass")
            self.indent -= 1
            if s[2]:
                self.emit(f"except Exception as _err:")
                self.indent += 1
                self.emit(f"{s[2]} = str(_err)")
            else:
                self.emit("except Exception:")
                self.indent += 1
            for b in s[3]: self.comp_stmt(b, in_class)
            if not s[3]: self.emit("pass")
            self.indent -= 1
        elif k == 'repeat':
            self.emit(f"for {s[1]} in {self.comp_expr(s[2])}:")
            self.indent += 1
            for b in s[3]: self.comp_stmt(b, in_class)
            if not s[3]: self.emit("pass")
            self.indent -= 1
        elif k == 'define':
            params = ", ".join(s[2])
            self.emit(f"def {s[1]}({params}):")
            self.indent += 1
            for b in s[3]: self.comp_stmt(b, in_class=False)
            if not s[3]: self.emit("pass")
            self.indent -= 1
        elif k == 'class':
            name, parent, params, body = s[1], s[2], s[3], s[4]
            self.class_parents[name] = parent
            user_params = [p for p in params if p != 'self']
            init_params = ", ".join(["self"] + user_params)
            self.emit(f"class {name}:")
            self.indent += 1
            self.emit(f"def __init__({init_params}):")
            self.indent += 1
            self.emit(f"self._parent = _latest_instances.get({parent!r})")
            self.emit("self._counters = {}")
            self.emit(f"_latest_instances[{name!r}] = self")
            for b in body:
                if b[0] != 'define':
                    self.comp_stmt(b, in_class=True)
            self.indent -= 1
            for b in body:
                if b[0] == 'define':
                    self.comp_stmt(b, in_class=True)
            self.indent -= 1
        elif k == 'counteradd':
            cname = s[1]
            self.emit(f"{cname} = _TetherCounter(self)")
            self.emit(f"self.{cname} = {cname}")
            self.emit(f"self._counters[{cname!r}] = {cname}")
        elif k == 'set_prop':
            obj, prop, val = s[1], s[2], self.comp_expr(s[3])
            if prop == 'initial_point':
                self.emit(f"if isinstance({obj}, _TetherCounter): {obj}.value = {val}")
                self.emit(f"else: {obj}.{prop} = {val}")
            else:
                self.emit(f"{obj}.{prop} = {val}")
        elif k == 'inc_prop':
            obj, prop, amt = s[1], s[2], self.comp_expr(s[3])
            self.emit(f"if isinstance({obj}.{prop}, _TetherCounter): {obj}.{prop}.add({amt})")
            self.emit(f"else: {obj}.{prop} += {amt}")
        elif k == 'expr':
            self.emit(self.comp_expr(s[1]))

def comp_expr(self, n):
        k = n[0]
        if k == 'lit': return repr(n[1])
        if k == 'neg': return f"(-{self.comp_expr(n[1])})"
        if k == 'list': return "[" + ", ".join(self.comp_expr(x) for x in n[1]) + "]"
        if k == 'ask': return f"_tether_ask({self.comp_expr(n[1])})"
        if k == 'var': return n[1]
        if k == 'index': return f"{self.comp_expr(n[1])}[{self.comp_expr(n[2])}]"
        if k == 'get_prop': return f"{self.comp_expr(n[1])}.{n[2]}"
        if k == 'not': return f"(not {self.comp_expr(n[1])})"
        if k == 'logic': return f"({self.comp_expr(n[2])} {n[1]} {self.comp_expr(n[3])})"
        if k == 'cmp': return f"({self.comp_expr(n[2])} {n[1]} {self.comp_expr(n[3])})"
        if k == 'binop': return f"({self.comp_expr(n[2])} {n[1]} {self.comp_expr(n[3])})"
        if k == 'method_call':
            obj, mname, args = self.comp_expr(n[1]), n[2], ", ".join(self.comp_expr(a) for a in n[3])
            if mname == 'len': return f"len({obj})"
            return f"{obj}.{mname}({args})"
        if k == 'call':
            args = ", ".join(self.comp_expr(a) for a in n[2])
            return f"{n[1]}({args})"


def start_repl():
    print("Tether v1.0 Interactive Shell (type 'exit' to quit)")
    interp = Interpreter()
    buffer, depth = [], 0
    while True:
        try:
            line = input("... " if depth > 0 else "tth> ")
            if line.strip() == "exit" and depth == 0:
                break
            if not line.strip():
                continue
            tokens = tokenize(line)
            for k, _ in tokens:
                if k in ('IF', 'TRY', 'R_LOOP', 'DEFINE', 'CLASS'):
                    depth += 1
                elif k == 'END':
                    depth = max(0, depth - 1)
            buffer.append(line)
            if depth == 0:
                interp.run(Parser(tokenize("\n".join(buffer))).parse())
                buffer = []
        except Exception as e:
            print(f"TetherError: {e}")
            buffer, depth = [], 0

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] in ("--compile", "-c"):
            if len(sys.argv) < 3 or not sys.argv[2].endswith(".tth"):
                print("TetherError: Usage: python tether.py --compile <file.tth>")
                sys.exit(1)
            src_file = sys.argv[2]
            out_file = src_file[:-4] + ".py"
            with open(src_file, "r", encoding="utf-8") as f:
                ast = Parser(tokenize(f.read())).parse()
            py_code = Compiler().compile(ast)
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(py_code)
            print(f"Compiled '{src_file}' -> '{out_file}'")
        else:
            filename = sys.argv[1]
            if not filename.endswith(".tth"):
                print(f"TetherError: Expected a '.tth' file, got '{filename}'")
                sys.exit(1)
            with open(filename, "r", encoding="utf-8") as f:
                Interpreter().run(Parser(tokenize(f.read())).parse())
    else:
        start_repl()
