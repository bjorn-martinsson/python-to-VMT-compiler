import sys
import io
from colorama import init, Fore, Style

# colorama is initialised in print_debug_view (needed for Windows support)

# Fancy colored print
OUTPUT = [] # every printed line as (color, kind, text). kind is 'code', 'proxy' or 'comment'

# Fancy colored print
def cprint(*out, color=Fore.WHITE, kind='comment', **kwargs):
    # Format exactly like print would, but keep the text to print it at the end
    buffer = io.StringIO()
    print(*out, file=buffer, **kwargs)
    for line in buffer.getvalue().rstrip('\n').split('\n'):
        OUTPUT.append((color, kind, line))

def print_original_code(*out, **kwargs):
    tab_depth = kwargs.pop('tab_depth', 0)
    sep = kwargs.pop('sep', '\n')
    
    color = Fore.GREEN

    first = True
    out_with_sep = []
    for x in out:
        if not first:
            out_with_sep.append(sep)
        out_with_sep.append(str(x))
        first = False

    cprint(kind='code') # Empty new line for visability
    
    for line in ''.join(out_with_sep).split('\n'):
        if tab_depth:
            cprint(' '*(4 * tab_depth - 1), line.lstrip(), color=color, kind='code', **kwargs)
        else:
            cprint(line.lstrip(), color=color, kind='code', **kwargs)

def original_lines(source, lineno, end_lineno):
    """The source lines of a statement (1-based, inclusive), together with the
    comment lines just above it. Comments are not part of the AST, so they are
    found by looking at the lines before the statement: everything up to the
    previous line of code that is a comment or empty."""
    lines = scripts[source].split('\n')
    start = lineno - 1
    while start > 0 and (lines[start - 1].strip().startswith('#') or not lines[start - 1].strip()):
        start -= 1
    while start < lineno - 1 and not lines[start].strip():
        start += 1      # no empty lines before the first comment
    return lines[start:end_lineno]

def print_debug_info(*out, **kwargs):
    tab_depth = kwargs.pop('tab_depth', 0)
    
    color = Fore.WHITE
    if tab_depth:
        cprint(' '*(4 * tab_depth - 1), *out, color=color, **kwargs)
    else:
        cprint(*out, color=color, **kwargs)

def print_extra_info(*out, **kwargs):
    tab_depth = kwargs.pop('tab_depth', 0)
    
    color = Fore.BLUE
    if tab_depth:
        cprint(' '*(4 * tab_depth - 1), *out, color=color, **kwargs)
    else:
        cprint(*out, color=color, **kwargs)

def variable_VMT_name(var):
    if isinstance(var, (bool, int)):
        var = float(var)
    return f"\"${var}\""

def print_VMT_code(*out, **kwargs):
    tab_depth = kwargs.pop('tab_depth', 0)
    
    color = Fore.RED
    if tab_depth:
        cprint(' '*(4 * tab_depth - 1), *out, color=color, kind="proxy", **kwargs)
    else:
        cprint(*out, color=color, kind="proxy", **kwargs)

VMT_FUNCTIONS = {
        'Add' : ['srcVar1', 'srcVar2', 'resultVar'],
        'Multiply' : ['srcVar1', 'srcVar2', 'resultVar'],
        'Subtract' : ['srcVar1', 'srcVar2', 'resultVar'],
        'Divide' : ['srcVar1', 'srcVar2', 'resultVar'],
        'Equals' : ['srcVar1', 'resultVar'],
        'Abs' : ['srcVar1', 'resultVar'],
        'Frac' : ['srcVar1', 'resultVar'],
        'Int' : ['srcVar1', 'resultVar'],
        'Clamp' : ['min', 'max', 'srcVar1', 'resultVar'],
        'LessOrEqual' : ['lessEqualVar', 'greaterVar', 'srcVar1', 'srcVar2', 'resultVar'],
        'SelectFirstIfNonZero' : ['srcVar1', 'srcVar2', 'resultVar'],
        'WrapMinMax' : ['srcVar1', 'minVal', 'maxVal', 'resultVar'],
        'Exponential' : ['minVal', 'maxVal', 'srcVar1', 'offset', 'scale', 'resultVar'],
        'Sine' : ['sineperiod', 'sinemin', 'sinemax', 'timeoffset', 'resultVar'],
        'LinearRamp' : ['rate', 'initialValue', 'resultVar'],
        'CurrentTime' : ['resultVar'],
        'UniformNoise' : ['minVal', 'maxVal', 'resultVar'],
        'GaussianNoise' : ['mean', 'halfWidth', 'minVal', 'maxVal', 'resultVar'],
        'MatrixRotate' : ['axisVar', 'angle', 'resultVar'],
        'PlayerProximity' : ['scale', 'resultVar'],
        'PlayerTeamMatch' : ['resultVar'],
        'PlayerView' : ['scale', 'resultVar'],
        'PlayerSpeed' : ['scale', 'resultVar'],
        'PlayerPosition' : ['scale', 'resultVar'],
        'EntitySpeed' : ['resultVar'],
        'EntityRandom' : ['scale', 'resultVar'],
        'Health' : ['scale', 'resultVar'],
        'IsNPC' : ['scale', 'resultVar'],
        'ConVar' : ['convar', 'resultVar'],
}

VMT_CALLS = [] # every proxy call as (function name, [(parameter, argument), ...])

def print_VMT_call(*out, **kwargs):
    fname, *args = out
    assert fname in VMT_FUNCTIONS
    assert len(args) == len(VMT_FUNCTIONS[fname])
    VMT_CALLS.append((fname, list(zip(VMT_FUNCTIONS[fname], args))))

    inside_par = []
    for call_arg, arg in zip(VMT_FUNCTIONS[fname], args):
        inside_par.append(f'{call_arg} {variable_VMT_name(arg)}')
    
    s = f'{fname} {'{'} {'  '.join(inside_par)} {'}'}'
    print_VMT_code(s, **kwargs)   

# tab_depth is used for printing, it has no functional use
# depth is the current stack depth. Operations that need to
# use temporary variables start with tmp{depth}

LOW_LEVEL_FUNCTIONS = set()

def assert_stack_decorator(n):
    # Only res is allowed to be "tmp%d"%(depth)
    # This is a quick check the basic operations haven't been
    # called incorrectly
    def decorator(f):
        LOW_LEVEL_FUNCTIONS.add(f.__name__)

        def g(*args):
            assert len(args) == n + 2
            depth = args[n]
            tab_depth = args[n + 1]
            assert depth >= 0
            assert tab_depth >= 0

            for i in range(1, n):
                assert args[i] != 'tmp%d' % depth

            return f(*args)
        
        return g
    return decorator


# Assign and arithmetic

@assert_stack_decorator(n=2)
def ASSIGN(res, a, depth, tab_depth):
    # res = a
    print_debug_info(res, '=', a, tab_depth=tab_depth)
    print_VMT_call('Equals', a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def ASSIGN_INDEX0(res, a, depth, tab_depth):
    # res = a[0]
    a_with_index = a + f'[0]'
    print_debug_info(res, '=', a_with_index, tab_depth=tab_depth)
    print_VMT_call('Clamp', a_with_index, a_with_index, 0.0, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def ASSIGN_INDEX1(res, a, depth, tab_depth):
    # res = a[1]
    a_with_index = a + f'[1]'
    print_debug_info(res, '=', a_with_index, tab_depth=tab_depth)
    print_VMT_call('Clamp', a_with_index, a_with_index, 0.0, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def ASSIGN_INDEX2(res, a, depth, tab_depth):
    # res = a[2]
    a_with_index = a + f'[2]'
    print_debug_info(res, '=', a_with_index, tab_depth=tab_depth)
    print_VMT_call('Clamp', a_with_index, a_with_index, 0.0, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def ABS(res, a, depth, tab_depth):
    # res = |a|
    print_debug_info(res, '= abs(', a, ')', tab_depth=tab_depth)
    print_VMT_call('Abs', a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def ADD(res, a, b, depth, tab_depth):
    # res = a + b
    print_debug_info(res, '=', a, '+', b, tab_depth=tab_depth)
    print_VMT_call('Add', a, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def ADD_ASSIGN(res, a, depth, tab_depth):
    # res += a
    print_debug_info(res, '+=', a, tab_depth=tab_depth)
    print_VMT_call('Add', res, a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def SUB(res, a, b, depth, tab_depth):
    # res = a - b
    print_debug_info(res, '=', a, '-', b, tab_depth=tab_depth)
    print_VMT_call('Subtract', a, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def SUB_ASSIGN(res, a, depth, tab_depth):
    # res -= a
    print_debug_info(res, '-=', a, tab_depth=tab_depth)
    print_VMT_call('Subtract', res, a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def MUL(res, a, b, depth, tab_depth):
    # res = a * b
    print_debug_info(res, '=', a, '*', b, tab_depth=tab_depth)
    print_VMT_call('Multiply', a, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def MUL_ASSIGN(res, a, depth, tab_depth):
    # res *= a
    print_debug_info(res, '*=', a, tab_depth=tab_depth)
    print_VMT_call('Multiply', res, a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def DIV(res, a, b, depth, tab_depth):
    # res = a / b
    print_debug_info(res, '=', a, '/', b, tab_depth=tab_depth)
    print_VMT_call('Divide', a, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def DIV_ASSIGN(res, a, depth, tab_depth):
    # res /= a
    print_debug_info(res, '/=', a, tab_depth=tab_depth)
    print_VMT_call('Divide', res, a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def RDIV_ASSIGN(res, a, depth, tab_depth):
    # res \= a
    # This means res = a/res
    print_debug_info(res, '\\=', a, tab_depth=tab_depth)
    print_VMT_call('Divide', a, res, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def FRAC(res, a, depth, tab_depth):
    # res = a - (float)(int)a, keeps the sign of a.
    # The int cast overflows for |a| >= 2^31, so only use it on bounded values.
    print_debug_info(res, '= frac(', a, ')', tab_depth=tab_depth)
    print_VMT_call('Frac', a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=4)
def CLAMP(res, a, lo, hi, depth, tab_depth):
    # res = min(max(a, lo), hi)
    print_debug_info(res, '= clamp(', a, ',', lo, ',', hi, ')', tab_depth=tab_depth)
    print_VMT_call('Clamp', lo, hi, a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=4)
def WRAP(res, a, lo, hi, depth, tab_depth):
    # res = a wrapped into [lo, hi), but exact negative multiples of the range give hi.
    # Uses an int cast internally: needs |(a - lo) / (hi - lo)| < 2^31.
    print_debug_info(res, '= wrapminmax(', a, ',', lo, ',', hi, ')', tab_depth=tab_depth)
    print_VMT_call('WrapMinMax', a, lo, hi, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def EXP(res, a, depth, tab_depth):
    # res = e ** a (Exponential with scale 1, offset 0 and no clamping)
    print_debug_info(res, '= exp(', a, ')', tab_depth=tab_depth)
    # The -3.4e38, 3.4e38 is to avoid clamping.
    print_VMT_call('Exponential', -3.4028234663852886e+38, 3.4028234663852886e+38, a, 0.0, 1.0, res, tab_depth=tab_depth)

# Logics
@assert_stack_decorator(n=3)
def LOGIC_AND(res, a, b, depth, tab_depth):
    # res = a && b
    print_debug_info(res, '=', a, '&&', b, tab_depth=tab_depth)
    print_VMT_call('Multiply', a, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def LOGIC_AND_ASSIGN(res, a, depth, tab_depth):
    # res &&= a
    print_debug_info(res, '&&=', a, tab_depth=tab_depth)
    print_VMT_call('Multiply', res, a, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def LOGIC_AND_NOT(res, a, b, depth, tab_depth):
    # res = a && !b
    print_debug_info(res, '=', a, '&& not', b, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', a, False, b, False, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def LOGIC_AND_NOT_ASSIGN(res, a, depth, tab_depth):
    # res &&= !a
    print_debug_info(res, '&&= not', a, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', res, False, a, False, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def LOGIC_OR(res, a, b, depth, tab_depth):
    # res = a || b
    print_debug_info(res, '=', a, '||', b, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', b, True, a, False, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def LOGIC_OR_ASSIGN(res, a, depth, tab_depth):
    # res ||= a
    print_debug_info(res, '||=', a, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', res, True, a, False, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def LOGIC_OR_NOT(res, a, b, depth, tab_depth):
    # res = a || !b
    print_debug_info(res, '=', a, '|| not', b, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', True, a, b, False, res, tab_depth=tab_depth)

@assert_stack_decorator(n=2)
def LOGIC_OR_NOT_ASSIGN(res, a, depth, tab_depth):
    # res ||= !a
    print_debug_info(res, '||= not', a, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', True, res, a, False, res, tab_depth=tab_depth)


# Selectors
@assert_stack_decorator(n=3)
def SEL_IF(res, a, b, depth, tab_depth):
    # res = a (if b)
    print_debug_info('if', b, ':', res, '=', a, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', a, res, True, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def SEL_IF_NOT(res, a, b, depth, tab_depth):
    # res = a (if not b)
    print_debug_info('if not', b, ':', res, '=', a, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', res, a, True, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=4)
def SEL_BOOL(res, a, b, c, depth, tab_depth):
    # res = a if b else c
    print_debug_info(res, '=', a, 'if', b, 'else', c, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', a, c, True, b, res, tab_depth=tab_depth)

@assert_stack_decorator(n=5)
def SEL_EQ(res, a, b, c, d, depth, tab_depth):
    # res = a if b == c else d
    print_debug_info(res, '=', a, 'if', b, '==', c, 'else', d, tab_depth=tab_depth)
    tmp = 'tmp%d' % depth
    depth += 1
    print_VMT_call('LessOrEqual', a, d, b, c, tmp, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', tmp, d, c, b, res, tab_depth=tab_depth)
    depth -= 1

@assert_stack_decorator(n=5)
def SEL_OR(res, a, b, c, d, depth, tab_depth):
    # res = a if b || c else d
    print_debug_info(res, '=', a, 'if', b, '||', c, 'else', d, tab_depth=tab_depth)
    tmp = 'tmp%d' % depth
    depth += 1
    print_VMT_call('LessOrEqual', a, d, True, b, tmp, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', a, tmp, True, c, res, tab_depth=tab_depth)
    depth -= 1

@assert_stack_decorator(n=5)
def SEL_OR_NOT(res, a, b, c, d, depth, tab_depth):
    # res = a if b || !c else d
    print_debug_info(res, '=', a, 'if', b, '|| not', c, 'else', d, tab_depth=tab_depth)
    tmp = 'tmp%d' % depth
    depth += 1
    print_VMT_call('LessOrEqual', a, d, True, b, tmp, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', a, tmp, c, False, res, tab_depth=tab_depth)
    depth -= 1

@assert_stack_decorator(n=5)
def SEL_AND(res, a, b, c, d, depth, tab_depth):
    # res = a if b && c else d
    print_debug_info(res, '=', a, 'if', b, '&&', c, 'else', d, tab_depth=tab_depth)
    tmp = 'tmp%d' % depth
    depth += 1
    print_VMT_call('LessOrEqual', a, d, True, b, tmp, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', tmp, d, True, c, res, tab_depth=tab_depth)
    depth -= 1

@assert_stack_decorator(n=5)
def SEL_AND_NOT(res, a, b, c, d, depth, tab_depth):
    # res = a if b && not c else d
    print_debug_info(res, '=', a, 'if', b, '&& not', c, 'else', d, tab_depth=tab_depth)
    tmp = 'tmp%d' % depth
    depth += 1
    print_VMT_call('LessOrEqual', a, d, True, b, tmp, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', tmp, d, c, False, res, tab_depth=tab_depth)
    depth -= 1

@assert_stack_decorator(n=5)
def SEL_LEQ(res, a, b, c, d, depth, tab_depth):
    # res = a if b <= c else d
    print_debug_info(res, '=', a, 'if', b, '<=', c, 'else', d, tab_depth=tab_depth)
    print_VMT_call('LessOrEqual', a, d, b, c, res, tab_depth=tab_depth)

@assert_stack_decorator(n=3)
def SEL_NONZERO(res, a, b, depth, tab_depth):
    # res = a if a != 0 else b
    print_debug_info(res, '=', a, 'if', a, '!= 0 else', b, tab_depth=tab_depth)
    print_VMT_call('SelectFirstIfNonZero', a, b, res, tab_depth=tab_depth)

# Getters
@assert_stack_decorator(n=1)
def GET_SPEED(res, depth, tab_depth):
    # res = PlayerSpeed()
    print_debug_info(res, '= PlayerSpeed()', tab_depth=tab_depth)
    print_VMT_call('PlayerSpeed', 1.0, res, tab_depth=tab_depth)

@assert_stack_decorator(n=1)
def GET_TIME(res, depth, tab_depth):
    # res = CurrentTime()
    print_debug_info(res, '= CurrentTime()', tab_depth=tab_depth)
    print_VMT_call('CurrentTime', res, tab_depth=tab_depth)

@assert_stack_decorator(n=1)
def GET_POS(res, depth, tab_depth):
    # Warning: this returns a vector
    # res = PlayerPosition(scale=1.0)
    print_debug_info(res, '= PlayerPosition()', tab_depth=tab_depth)
    print_VMT_call('PlayerPosition', 1.0, res, tab_depth=tab_depth)

scripts = {}
def label_tree(tree, source_name):
    # This recursively visits every node in the tree
    for node in ast.walk(tree):
        node.source_file = source_name
    return tree

scripts['main.py'] = """
x,y,z = PlayerPosition()
v = PlayerSpeed()
t = CurrentTime()

dx = x - prev_x
dy = y - prev_y
dz = z - prev_z
dt = t - prev_t
dv = v - prev_v

dist = (dx**2 + dy**2)**0.5
# sqrt using 4 iterations of newtons method -> sqrt = 0.5(sqrt + number/sqrt)
# with initial guess -> abs(dx) + abs(dy)

if (dist <= 100): # not being teled
  total_dist = total_dist + dist
  timer = timer + dt

if (abs(dv) >= 100): # detect getting hit by rocket/ jumping / bonking something
  prev_timer = 0.0
  prev_total_dist = 0.0
  timer = 0.0
  total_dist = 0.0  

if (timer > 0.0):
  speedo = (total_dist + prev_total_dist) / (timer + prev_timer) 

if (timer >= timer_delay):
  prev_timer = timer
  prev_total_dist = total_dist
  total_dist = 0.0
  timer = 0.0

if (abs(dz) <= eps):
  speedo = v

prev_x = x
prev_y = y
prev_z = z
prev_t = t
prev_v = v
"""


function_definitions = {}
safe_functions = set() # Functions where return value is not an in parameter
hidden_functions = set() # Functions that are not printed

import ast
import inspect

RETURN_VAR = '__return__'

def normalize_return(func_def):
    """Rewrite a final `return <expr>` into `__return__ = <expr>; return __return__`.

    The inliner renames the returned variable to the caller's result variable,
    so it needs the function to end in `return <local variable>`. An expression,
    or an argument (which gets replaced by the caller's argument, not renamed),
    is first stored in a new local.
    """
    last = func_def.body[-1]
    assert isinstance(last, ast.Return), f'{func_def.name} must end with a return'
    args = {a.arg for a in func_def.args.args}

    if isinstance(last.value, ast.Tuple):
        # `return a, b`: every value must be its own local variable, since each
        # one gets renamed to one of the caller's targets
        assigns, names = [], []
        for i, elt in enumerate(last.value.elts):
            if isinstance(elt, ast.Name) and elt.id not in args and elt.id not in names:
                names.append(elt.id)
            else:
                name = f'{RETURN_VAR}{i}'
                assigns.append(ast.Assign(targets=[ast.Name(name, ast.Store())], value=elt))
                names.append(name)
        ret = ast.Return(value=ast.Tuple([ast.Name(n, ast.Load()) for n in names], ast.Load()))
        for n in assigns + [ret]:
            ast.copy_location(n, last)
        func_def.body[-1:] = assigns + [ret]
        ast.fix_missing_locations(func_def)
        return

    if isinstance(last.value, ast.Name) and last.value.id not in args:
        return # Already `return local_var`

    assign = ast.Assign(targets=[ast.Name(RETURN_VAR, ast.Store())], value=last.value)
    ret = ast.Return(value=ast.Name(RETURN_VAR, ast.Load()))
    ast.copy_location(assign, last)
    ast.copy_location(ret, last)
    ast.fix_missing_locations(func_def)
    func_def.body[-1:] = [assign, ret]

def register_function(safe=True, hidden=False):
    def decorator(func):
        """Decorator to attach AST and source metadata to a function."""
        # 1. Get the source code of the function
        source_script = inspect.getsource(func)
        
        # 1.5 Remove any extra indentation
        line0 = source_script.split('\n')[0]
        to_be_removed = len(line0) - len(line0.lstrip())
        source_script = '\n'.join(line[to_be_removed:] for line in source_script.split('\n'))

        # 2. Store without decorator
        source_script = '\n'.join(source_script.split('\n')[1:])
        func._ast_tree = register_source(func.__name__, source_script, safe, hidden)
        return func
    return decorator

def register_source(source, source_script, safe=True, hidden=False):
    """Register a function from the source text of its def (without decorators)."""
    assert source not in function_definitions and source not in LOW_LEVEL_FUNCTIONS, \
        f'a function called {source} already exists'
    scripts[source] = source_script
    if safe: safe_functions.add(source)
    if hidden: hidden_functions.add(source)

    # Parse into AST
    tree = ast.parse(source_script)
    normalize_return(tree.body[0])

    # Tell all node where they come from
    label_tree(tree, source)
    function_definitions[source] = tree
    return tree
register_safe_function = register_function(safe=True)
register_unsafe_function = register_function(safe=False, hidden=True)


import ast
import copy

def get_return_name(func_def):
    """Finds the variable name being returned."""
    for node in reversed(func_def.body):
        if isinstance(node, ast.Return):
            if isinstance(node.value, ast.Name):
                return node.value.id
            if isinstance(node.value, ast.Tuple):
                return [elt.id for elt in node.value.elts]
    return None

def get_all_locals(func_def, protected_names):
    """Finds all unique variables that are actually stored/used as data."""
    locals_found = set()
    
    # We walk the tree and look at parents to filter out function names
    for node in ast.walk(func_def):
        if isinstance(node, ast.Name):
            # 1. Skip if it's an argument (protected)
            if node.id in protected_names:
                continue
            
            # 2. Check the context to ensure it's not a function call
            # If it's a function call, the Name node will be the 'func' attribute of an ast.Call
            # We can detect this by checking the parent, but a simpler way is checking 
            # if the name is ever used in a 'Store' context.
            if isinstance(node.ctx, (ast.Store, ast.Load)):
                locals_found.add(node.id)
                
    # To truly filter out function calls, we exclude any names that only ever appear 
    # as the 'func' attribute of an ast.Call
    func_names = set()
    for node in ast.walk(func_def):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            func_names.add(node.func.id)
            
    return locals_found - func_names


def handle_call_inline(node, call_args, res_var, depth, hidden=False):
    func_def = function_definitions[node.source]
     
    # 1. Setup metadata
    formal_args = [arg.arg for arg in func_def.body[0].args.args]
    arg_map = dict(zip(formal_args, call_args))
    return_var = get_return_name(func_def.body[0])

    assert return_var != None
 
    # 2. Identify locals and build the renaming map
    # We define what shouldn't be renamed to 'tmp'
    protected = set(arg_map.keys())
    local_vars = get_all_locals(func_def, protected)
    
    # Build mapping: return_var gets mapped to res_var, others to tmpX.
    # For `return a, b` both are lists, mapped element by element.
    if isinstance(return_var, list):
        assert isinstance(res_var, list) and len(res_var) == len(return_var), \
            f'{node.source} returns {len(return_var)} values, use a tuple assignment with {len(return_var)} targets'
        rename_map = dict(zip(return_var, res_var))
    else:
        assert not isinstance(res_var, list), f'{node.source} returns a single value'
        rename_map = {return_var: res_var}
    current_depth = depth
    for var in local_vars:
        if var not in rename_map:
            rename_map[var] = f"tmp{current_depth}"
            current_depth += 1
            
    # 3. Apply transformation
    class InlineTransformer(ast.NodeTransformer):
        def visit_Name(self, node):
            # If it's an argument, map to the call_args
            if node.id in arg_map:
                node.id = arg_map[node.id]
            # If it's a local/return, map to the generated name
            elif node.id in rename_map:
                node.id = rename_map[node.id]
            return node

    new_body = copy.deepcopy(func_def)

    transformer = InlineTransformer()
    inline_body = [transformer.visit(stmt) for stmt in new_body.body[0].body]

    # Apply node_to_list
    func_body = function_definitions[node.source].body[0]
    if hidden:
        ret = [NodeMetadata('hidden_body', func_body.lineno, func_body.end_lineno, node.source)] + [node_to_list(n) for n in inline_body]
    else:
        ret = [NodeMetadata('body', func_body.lineno, func_body.end_lineno, node.source)] + [node_to_list(n) for n in inline_body]
    
    return ret, current_depth - depth


@register_safe_function
def sqrt(x):
    guess = (1.0   + x      ) * 4.3e-12
    guess = (guess + x/guess) * 2.1e-06
    guess = (guess + x/guess) * 0.0014
    guess = (guess + x/guess) * 0.037
    guess = (guess + x/guess) * 0.19
    guess = (guess + x/guess) * 0.41
    guess = (guess + x/guess) * 0.495
    guess = (guess + x/guess) * 0.5
    guess = (guess + x/guess) * 0.5
    
    guess = sel_ge(guess, guess, 0.0, 0.0)

    return guess

def internal_stuff(): 

    @register_unsafe_function
    def sel_leq(a,b,c,d):
        # return a if b <= c else d
        out = SEL_LEQ(a,b,c,d)
        return out
    
    @register_unsafe_function
    def sel_geq(a,b,c,d):
        # return a if b >= c else d
        out = SEL_LEQ(a,c,b,d)
        return out
    
    @register_unsafe_function
    def sel_le(a,b,c,d):
        # return a if b < c else d
        out = SEL_LEQ(d,c,b,a)
        return out

    @register_unsafe_function
    def sel_ge(a,b,c,d):
        # return a if b > c else d
        out = SEL_LEQ(d,b,c,a)
        return out
    
    @register_unsafe_function
    def sel_eq(a,b,c,d):
        # return a if b > c else d
        out = SEL_EQ(a,b,c,d)
        return out
    
    @register_unsafe_function
    def max(a,b):
        # return a if a <= b else b
        out = SEL_LEQ(b,a,b,a)
        return out
    
    @register_unsafe_function
    def min(a,b):
        # return a if a <= b else b
        out = SEL_LEQ(a,a,b,b)
        return out
    
    @register_unsafe_function
    def abs(a):
        # return abs(a)
        out = ABS(a)
        return out
    
    @register_unsafe_function
    def square(a):
        # return a**2
        out = a*a
        return out
    
    @register_unsafe_function
    def cube(a):
        # return a**3
        out = a*a*a
        return out
    
    @register_unsafe_function
    def __add__(a,b):
        # return a + b
        out = ADD(a,b)
        return out
    
    @register_unsafe_function
    def __sub__(a,b):
        # return a - b
        out = SUB(a,b)
        return out
    
    @register_unsafe_function
    def __mul__(a,b):
        # return a * b
        out = MUL(a,b)
        return out
    
    @register_unsafe_function
    def __div__(a,b):
        # return a / b
        out = DIV(a,b)
        return out
    
    @register_unsafe_function
    def PlayerSpeed():
        # return PlayerSpeed()
        out = GET_SPEED()
        return out
    
    @register_unsafe_function
    def CurrentTime():
        # return CurrentTime()
        out = GET_TIME()
        return out
    
    @register_unsafe_function
    def PlayerPosition():
        # x, y, z = PlayerPosition()
        v = GET_POS()
        x = ASSIGN_INDEX0(v)
        y = ASSIGN_INDEX1(v)
        z = ASSIGN_INDEX2(v)
        return x, y, z

    @register_unsafe_function
    def floor(a):
        # 4 proxies, exact for every float32.
        # Every |a| >= 2^23 is already an integer, so clamping to any bound between
        # 2^23 and 2^31 keeps the int casts in Frac/WrapMinMax from overflowing
        # without changing the answer. WrapMinMax(fr, 0, 1) turns the signed
        # fraction into a - floor(a), in [0, 1).
        c = CLAMP(a, -1000000000.0, 1000000000.0)
        fr = FRAC(c)
        g = WRAP(fr, 0.0, 1.0)
        return a - g

    @register_unsafe_function
    def ceil(a):
        # 5 proxies, exact for every float32: ceil(a) = -floor(-a) = a + g(-a)
        n = -a
        c = CLAMP(n, -1000000000.0, 1000000000.0)
        fr = FRAC(c)
        g = WRAP(fr, 0.0, 1.0)
        return a + g

    @register_unsafe_function
    def round(a):
        # 3 proxies, rounds halves to even like Python. Exact for every float32
        # except 8388607.5. The constant must be exactly 2^24 - 1.
        # a - 16777215 lands where floats are 1 apart, which rounds away the fraction.
        # For large a, (a - v) is exactly what that rounding lost, so it is added back.
        v = a - 16777215.0
        return v + (a - v)

    @register_unsafe_function
    def __floordiv__(a, b):
        return floor(a / b)

    @register_unsafe_function
    def __mod__(a, b):
        # Python semantics: the result has the sign of b
        return a - b * floor(a / b)

    @register_safe_function
    def divmod(a, b):
        # q, r = divmod(a, b), like Python: q = a // b and r = a % b
        q = floor(a / b)
        return q, a - b * q

    # Divmod with floating point numbers can behave poorly because of floating point issues.
    # There are two fixes for this. Either use a very accurate divmod, or go for largest q such
    # that q * a <= b.

    @register_safe_function
    def accurate_divmod(x, y):
        # Exact x // y and x % y for y > 0 and |x / y| < 2^22 (about 4 million).
        # y = yh + yl and q = qh + ql with 12 significant bits each, so the four
        # products below are exact, and so is the remainder x - q*y.
        c = y * 4097.0
        yh = c - (c - y)                                  # Veltkamp split of y
        yl = y - yh
        p = x / y
        qh = (p + 51539607552.0) - 51539607552.0          # q rounded to a multiple of 4096
        ql = ((p - qh) + 12582912.0) - 12582912.0         # the rest of q (|ql| <= 2048)
        r = x - qh * yh
        r = r - qh * yl
        r = r - ql * yh
        r = r - ql * yl                                   # exact x - q*y, in about [-y/2, y/2]
        q = qh + ql
        q2 = sel_leq(q, 0.0, r, q - 1.0)                  # if r < 0: q - 1, r + y
        r2 = sel_leq(r, 0.0, r, r + y)
        return q2, r2
    
    @register_safe_function
    def float_divmod(x, y):
        # q, r = float_divmod(x, y): q is the largest whole number with q * y <= x,
        # where q * y is the float32 product (as the game computes it), and
        # r = x - q * y (exactly 0 when x is such a product). For y > 0.
        q0 = round(x / y)                                 # q, or q + 1
        q = sel_leq(q0, q0 * y, x, q0 - 1.0)              # q0 if q0 * y has been reached
        return q, x - q * y

    @register_safe_function
    def split_decimal(a, scale):
        # whole, fraction = split_decimal(a, scale) for 0 <= a < 2^31, with scale
        # a power of 10 up to 1000000 (100 for 2 decimals). whole is the whole
        # part of a, and fraction the rest counted in 1/scale, rounded like
        # Python's formatting ('%.2f' for 100): to the nearest, halves to even,
        # carried into whole if it rounds up to scale.
        # Exact: checked for every float32 fraction and every such scale.
        f = FRAC(a)
        whole = a - f
        k = round(f * scale)                # right, or one off
        c = f * 4097.0                      # f = fh + fl and scale = sh + sl with
        fh = c - (c - f)                    # 12 significant bits each, so all the
        fl = f - fh                         # products below are exact
        d = scale * 4097.0
        sh = d - (d - scale)
        sl = scale - sh
        e = fh * sh - k
        t1 = fh * sl
        t2 = fl * sh
        t3 = fl * sl
        lo = e + 0.5                        # f * scale - (k - 0.5), exact sign
        lo = lo + t1
        lo = lo + t2
        lo = lo + t3
        hi = e - 0.5                        # f * scale - (k + 0.5), exact sign
        hi = hi + t1
        hi = hi + t2
        hi = hi + t3
        odd = FRAC(k * 0.5)                 # 0.5 if k is odd: ties go to even
        fraction = k
        if hi > 0.0 or (hi == 0.0 and odd == 0.5):
            fraction = k + 1.0
        if lo < 0.0 or (lo == 0.0 and odd == 0.5):
            fraction = k - 1.0
        if fraction >= scale:               # rounded up to a whole one
            fraction = fraction - scale
            whole = whole + 1.0
        return whole, fraction

    @register_unsafe_function
    def frac(a):
        # a - int(a): the part after the point, with the sign of a (frac(-1.25) = -0.25).
        # Only for |a| < 2^31
        out = FRAC(a)
        return out

    @register_unsafe_function
    def clamp(a, lo, hi):
        # a, but at least lo and at most hi
        out = CLAMP(a, lo, hi)
        return out

    @register_unsafe_function
    def wrap_min_max(a, lo, hi):
        # a wrapped into [lo, hi), like lo + (a - lo) % (hi - lo). Exact negative
        # multiples of the range give hi instead of lo. Only for |(a - lo) / (hi - lo)| < 2^31
        out = WRAP(a, lo, hi)
        return out

    @register_unsafe_function
    def select_first_if_non_zero(a, b):
        # a if a != 0 else b
        out = SELECT_NONZERO(a, b)
        return out

    @register_unsafe_function
    def exponential(a):
        # e ** a
        out = EXP(a)
        return out


internal_stuff()


def get_keyword_at_line(lineno, keyword, source):
    source_lines = scripts[source].splitlines()
    # Adjust for 1-based indexing in AST
    line = source_lines[lineno - 1].strip()
    if line.startswith(keyword):
        return keyword
    return ""

def get_else_lineno(if_node, source):
    """Finds the line number of the 'else' keyword after the body of an if_node."""
    source_lines = scripts[source].splitlines()
    # Start looking after the end of the body
    start_search = if_node.body[-1].end_lineno + 1
    for i in range(start_search, len(source_lines)):
        if get_keyword_at_line(i, 'else', source):
            return i
    return if_node.end_lineno

import ast

class NodeMetadata:
    def __init__(self, name, lineno, end_lineno, source):
        self.name = name
        self.lineno = lineno
        self.end_lineno = end_lineno
        self.source = source
    
    def __repr__(self):
        # Shows both lines if it spans multiple, otherwise just the one
        line_info = f"line {self.lineno}" if self.lineno == self.end_lineno else f"lines {self.lineno}-{self.end_lineno}"
        return f"Node({self.name}, {self.source}:{line_info})"

def node_to_list(node):
    # Retrieve line numbers; default to 0 if not present
    start = getattr(node, 'lineno', 0)
    end = getattr(node, 'end_lineno', start)
    source = getattr(node, 'source_file', 'unknown')

    # Constants: Include metadata
    if isinstance(node, ast.Constant):
        return NodeMetadata(node.value, start, end, source)
    
    # Variables: Include metadata
    elif isinstance(node, ast.Name):
        return NodeMetadata(node.id, start, end, source)
    
    # Unary minus and plus
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        if isinstance(node.op, ast.UAdd):
            return node_to_list(node.operand)
        if isinstance(node.operand, ast.Constant):
            # -2.0 is one constant, not an operation
            return NodeMetadata(-node.operand.value, start, end, source)
        # -x is compiled as 0.0 - x
        zero = ast.Constant(0.0)
        binop = ast.BinOp(left=zero, op=ast.Sub(), right=node.operand)
        for n in zero, binop:
            ast.copy_location(n, node)
            n.source_file = source
        return node_to_list(binop)

    # Assignment
    elif isinstance(node, ast.Assign):
        # If left hand side is a tuple
        if isinstance(node.targets[0], ast.Tuple):
            targets = [var.id for var in node.targets[0].elts]
            return [NodeMetadata('=', start, end, source), targets, node_to_list(node.value)]
        else:
            target = node.targets[0].id
            return [NodeMetadata('=', start, end, source), target, node_to_list(node.value)]
    
    # Augmented assignment: x += e  ->  x = x + e
    elif isinstance(node, ast.AugAssign):
        assert isinstance(node.target, ast.Name), 'Only simple variables can be augmented-assigned'
        left = ast.Name(node.target.id, ast.Load())
        binop = ast.BinOp(left=left, op=node.op, right=node.value)
        for n in (left, binop):
            ast.copy_location(n, node)
            n.source_file = source
        return [NodeMetadata('=', start, end, source), node.target.id, node_to_list(binop)]

    # Binary Operations
    elif isinstance(node, ast.BinOp):
        #op_map = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/', ast.Pow: '**'}
        #op_name = op_map.get(type(node.op), type(node.op).__name__)
        #return [NodeMetadata(op_name, start, end, source), node_to_list(node.left), node_to_list(node.right)]

        if type(node.op) == ast.Pow:
            assert type(node.right) == ast.Constant
            match node.right.value:
                case 0.5:
                    return [NodeMetadata('function', 1, 2, 'sqrt'), [node_to_list(node.left)]]
                case 2.0:
                    return [NodeMetadata('function', 1, 2, 'square'), [node_to_list(node.left)]]
                case 3.0:    
                    return [NodeMetadata('function', 1, 2, 'cube'), [node_to_list(node.left)]]
            assert False
        
        op_map = {ast.Add: '__add__', ast.Sub: '__sub__', ast.Mult: '__mul__', ast.Div: '__div__',
                  ast.FloorDiv: '__floordiv__', ast.Mod: '__mod__'}
        op_name = op_map.get(type(node.op), type(node.op).__name__)
        return [NodeMetadata('function', 1, 2, op_name), [node_to_list(node.left), node_to_list(node.right)]]
    
    # Comparisons
    elif isinstance(node, ast.Compare):
        op_type = type(node.ops[0])
        op_map = {
            ast.Lt: '<', ast.LtE: '<=', ast.Gt: '>', 
            ast.GtE: '>=', ast.Eq: '==', ast.NotEq: '!='
        }
        op_symbol = op_map.get(op_type, op_type.__name__)
        return [NodeMetadata(op_symbol, start, end, source), node_to_list(node.left), node_to_list(node.comparators[0])]

    # If/Else/Elif Statements
    # This step is complicated because of the way python AST handles "else if" and "elif" identially.
    # But because I want to closely match the original code, I need to seperate the cases here.
    elif isinstance(node, ast.If):
        # Header Metadata
        header_end = node.test.end_lineno
        header_meta = NodeMetadata('if', start, header_end, source)
        res = [header_meta, node_to_list(node.test)]
        
        # Body
        body_start = node.body[0].lineno
        body_end = node.body[-1].end_lineno
        res.append([NodeMetadata('body', body_start, body_end, source)] + [node_to_list(n) for n in node.body])
        
        # Handle orelse
        if node.orelse:
            # Detect ELIF
            if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
                nested_if = node.orelse[0]
                if get_keyword_at_line(nested_if.lineno, 'elif', source):
                    # elif acts like an if: header + body
                    res.append([NodeMetadata('elif', nested_if.lineno, nested_if.test.end_lineno, source)] + [node_to_list(nested_if)])
                else:
                    # else: if
                    else_line = get_else_lineno(node, source)
                    res.append([NodeMetadata('else', else_line, else_line, source), node_to_list(nested_if)])
            else:
                # Plain ELSE
                else_line = get_else_lineno(node, source)
                body = [node_to_list(n) for n in node.orelse]
                res.append([NodeMetadata('else', else_line, else_line, source), [NodeMetadata('body', None, None, source), *body]])
        return res
    
    # Boolean Operations (and, or)
    elif isinstance(node, ast.BoolOp):
        op = 'or' if isinstance(node.op, ast.Or) else 'and'
        # Python stores `a or b or c` as one BoolOp with three values.
        # Fold it into binary operations from the left: (a or b) or c
        values = [node_to_list(val) for val in node.values]
        res = values[0]
        for val in values[1:]:
            res = [NodeMetadata(op, start, end, source), res, val]
        return res
    
    # Function Calls
    elif isinstance(node, ast.Call):
        if node.func.id in function_definitions:
            func_body = function_definitions[node.func.id].body[0]
#            print([node_to_list(val) for val in node.args], 'node?')
            return [NodeMetadata('function', func_body.lineno, func_body.end_lineno, node.func.id), [node_to_list(val) for val in node.args]]
#            # Inline the function body
#            inline_body = handle_call_inline(node)
#            # Process the body as a list of operations
#            func_body = function_definitions[node.func.id].body[0]
#            body = [NodeMetadata('body', func_body.lineno, func_body.end_lineno, node.func.id)] + [node_to_list(n) for n in inline_body]
#            return [NodeMetadata('function', func_body.lineno, func_body.end_lineno, node.func.id), body]
        elif node.func.id in LOW_LEVEL_FUNCTIONS:
            return [NodeMetadata('internal_function', None, None, node.func.id), [node_to_list(val) for val in node.args]]
        else:
            # Standard call if not in registry

            # Dont allow for now
            print('Called unknown function:', node.func.id)
            assert False
            return [NodeMetadata(node.func.id, start, end), *[node_to_list(arg) for arg in node.args]]
    
    elif isinstance(node, ast.Pass):
        return [NodeMetadata('pass', start, end, source)]
    
    elif isinstance(node, ast.Return):
        return [NodeMetadata('return', start, end, source), node_to_list(node.value)]

    # Tuple of values. Only used by `return a, b` (after normalize_return all plain names)
    elif isinstance(node, ast.Tuple):
        return [NodeMetadata('tuple', start, end, source), *[node_to_list(elt) for elt in node.elts]]

    # Unexpected case in parser
    
    print('node?', node)
    assert False
    return None


depth = 0
def dfs(tree, p=True, store_only_if_p_is=True, tab_depth=0, true_false_mode=None, res_var=None):

    # p is logical statement used for if statement
    # variables can only be assigned if p==store_only_if_p_is
    # This is done to emulate the lack of if-statement in vmt:s

    # tab_depth is there just to make prints more pretty

    # true_false_mode = (true_val, false_val) is an optimal parameter that 
    # can be given to a non-trivial boolean expression.
    # The return variable in true false mode is always res_val.
    # If boolean expression is true, then res_val is assigned true_val
    # otherwise res_val is assigned false_val
    # This mode is there to make use of common tricks to save operations
    # in vmt scripts.

    # res_var is the request (temporary) variable to put the result in. 
    # If it is none, then it should be placed in tmp[depth].

    if not isinstance(tree, list):
        # Base case, leaf reached
        assert not true_false_mode
        assert not res_var
        return tree.name
   
    global depth
    match tree[0].name:
        case 'body':
            assert not true_false_mode
            assert not res_var
             
            if p == (not store_only_if_p_is):
                print_extra_info('# Inside hardcoded if-false, skipping...', tab_depth=tab_depth)
                return
            
            prev_line = None # Avoid printing lines that did not exist in original AST
            for node in tree[1:]:
                if node[0].name != 'if' and node[0].lineno != prev_line:
                    prev_line = node[0].lineno
                    for ind in range(node[0].lineno - 1, node[0].end_lineno):
                        orig_code = original_lines(tree[0].source, node[0].lineno, node[0].end_lineno)
                        print_original_code(*orig_code, sep='\n', tab_depth=tab_depth)
                ans = dfs(node, p, store_only_if_p_is, tab_depth)
            
            return ans
        
        case 'hidden_body':
            # Same as body, except dont print anything
            assert not true_false_mode
            assert not res_var
             
            if p == (not store_only_if_p_is):
                return

            for node in tree[1:]:
                ans = dfs(node, p, store_only_if_p_is, tab_depth)
            
            return ans

        case 'tuple':
            # Only from `return a, b`: the values are already in the caller's targets
            assert not true_false_mode
            assert not res_var
            assert all(not isinstance(elt, list) for elt in tree[1:])
            
            return [elt.name for elt in tree[1:]]

        case 'pass':
            assert not true_false_mode
            assert not res_var
            
            return
        
        case '=':
            assert not true_false_mode
            assert not res_var
            assert len(tree) == 3
            _, var, res = tree
            
            tuple_assignment = isinstance(var, list)
            if tuple_assignment:
                # a, b = f(...) where f ends with `return x, y`
                assert isinstance(res, list) and res[0].name == 'function', \
                    'Tuple assignment needs a function call on the right-hand side'

                if p == store_only_if_p_is: # If not in an if-statement
                    ret = dfs(res, p, store_only_if_p_is, tab_depth, res_var=list(var))
                    assert ret == list(var)
                elif p == (not store_only_if_p_is):
                    # This case should be handled earlier, hardcoded if-False
                    assert False
                else:
                    # Compute all values into tmps, then select each one into its target
                    orig_depth = depth
                    tmps = ['tmp%d' % (depth + i) for i in range(len(var))]
                    depth += len(var)
                    ret = dfs(res, p, store_only_if_p_is, tab_depth, res_var=tmps)
                    assert ret == tmps
                    for target, tmp in zip(var, tmps):
                        if store_only_if_p_is:
                            SEL_IF(target, tmp, p, depth, tab_depth)
                        else:
                            SEL_IF_NOT(target, tmp, p, depth, tab_depth)
                    depth = orig_depth
                return var
            else:
                if p == store_only_if_p_is:
                    ## print_debug_info(var, '=', res, tab_depth=tab_depth)
                    if isinstance(res, list):
                        res = dfs(res, p, store_only_if_p_is, tab_depth, res_var=var)
                        assert res == var
                    else:
                        res = dfs(res, p, store_only_if_p_is, tab_depth)
                        depth += 1
                        ASSIGN(var, res, depth, tab_depth)
                        depth -= 1
                elif p == (not store_only_if_p_is):
                    # This case should be handled earlier, hardcoded if-Flase
                    assert False
                
                elif store_only_if_p_is == True:
                    res = dfs(res, p, store_only_if_p_is, tab_depth)
                    ## print_debug_info('if', p, ':', var, '=', res, tab_depth=tab_depth)
                    depth += 1
                    SEL_IF(var, res, p, depth, tab_depth)
                    depth -= 1
                else: # store_only_if_p_is == False
                    res = dfs(res, p, store_only_if_p_is, tab_depth)
                    ##print_debug_info('if not', p, ':', var, '=', res, tab_depth=tab_depth)
                    depth += 1
                    SEL_IF_NOT(var, res, p, depth, tab_depth)
                    depth -= 1
                return var

        case '==' | '<=' | '<' | '>' | '>=':
            match tree[0].name:
                case '==':
                    selector = lambda res,a,b,c,d, depth, tab_depth: SEL_EQ (res,a,b,c,d, depth, tab_depth)
                case '<=':
                    selector = lambda res,a,b,c,d, depth, tab_depth: SEL_LEQ(res,a,b,c,d, depth, tab_depth)
                case '<':
                    selector = lambda res,a,b,c,d, depth, tab_depth: SEL_LEQ(res,d,c,b,a, depth, tab_depth)
                case '>':
                    selector = lambda res,a,b,c,d, depth, tab_depth: SEL_LEQ(res,d,b,c,a, depth, tab_depth)
                case '>=':
                    selector = lambda res,a,b,c,d, depth, tab_depth: SEL_LEQ(res,a,c,b,d, depth, tab_depth)

            assert len(tree) == 3
            
            if not res_var:
                res_var = 'tmp%d' % depth

            if not true_false_mode:
                true_false_mode = (True, False)

            _, a, b = tree
            
            true_var, false_var = true_false_mode
            
            if isinstance(a, list) and isinstance(b, list):
                tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                depth += 1
                tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                depth -= 1
                
                ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '==', tmp2, 'else', false_var, tab_depth=tab_depth)

                depth += 2
                selector(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                depth -= 2
            
            elif isinstance(a, list):
                tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                
                ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '==', tmp2, 'else', false_var, tab_depth=tab_depth)

                depth += 1
                selector(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                depth -= 1
            
            elif isinstance(b, list):
                tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                
                ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '==', tmp2, 'else', false_var, tab_depth=tab_depth)

                depth += 1
                selector(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                depth -= 1
            else:
                tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                
                ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '==', tmp2, 'else', false_var, tab_depth=tab_depth)

                selector(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)

            return res_var

        case 'if':
            # Note this is a plain if
            assert len(tree) == 3 or len(tree) == 4
            assert not true_false_mode
            assert not res_var

            orig_depth = depth
            
            orig_code = original_lines(tree[0].source, tree[0].lineno, tree[0].end_lineno)
            print_original_code(*orig_code, sep='\n', tab_depth=tab_depth)
            
            if p != True: # We are part of nested if-statements
                if isinstance(tree[1], list):
                    if store_only_if_p_is:
                        res = dfs(tree[1], p, store_only_if_p_is, tab_depth, true_false_mode = (p, False))
                    else:
                        res = dfs(tree[1], p, store_only_if_p_is, tab_depth, true_false_mode = (p, True))
                    p = res
                else:
                    res = 'tmp%d' % depth
                    tmp = dfs(tree[1], p, store_only_if_p_is, tab_depth)
                    if store_only_if_p_is:
                        ##print_debug_info(res, '=', p, '&&', tmp, tab_depth=tab_depth)
                        LOGIC_AND(res, p, tmp, depth, tab_depth)
                        p = res
                    else:
                        ##print_debug_info(res, '=', p, '|| not', tmp, tab_depth=tab_depth)
                        LOGIC_OR_NOT(res, p, tmp, depth, tab_depth)
                        p = res
                depth += 1
                assert p == 'tmp%d' % (depth - 1)
            else:
                if isinstance(tree[1], list):
                    if store_only_if_p_is:
                        p = dfs(tree[1], p, store_only_if_p_is, tab_depth, true_false_mode = (True, False))
                        depth += 1
                        assert p == 'tmp%d' % (depth - 1)
                    else:
                        pass
                else:
                    if store_only_if_p_is:
                        tmp = dfs(tree[1], p, store_only_if_p_is, tab_depth)
                        # We must store the result in a seperate variable
                        # since tmp might not be a constant

                        if tmp == True or tmp == False:
                            p = tmp
                        else:
                            p = 'tmp%d' % depth
                            ##print_debug_info(p, '=', tmp, tab_depth=tab_depth)
                            ASSIGN(p, tmp, depth, tab_depth)
                            depth += 1
                            assert p == 'tmp%d' % (depth - 1)
                    else:
                        pass

            if p == store_only_if_p_is:
                pass # Trivial case
            elif p == (not store_only_if_p_is):
                pass # Trivial case
            else:
                print_extra_info('# Condition', p, '==', store_only_if_p_is, tab_depth=tab_depth)
            
            if len(tree) <= 4:
                # Main body
                tab_depth += 1
                dfs(tree[2], p, store_only_if_p_is, tab_depth)
                tab_depth -= 1

            if len(tree) == 4:
                # else/elif
                # Reverse current state of p
                dfs(tree[3], p, not store_only_if_p_is, tab_depth)
            
            depth = orig_depth
            return
        
        case 'elif':
            # If the tree, elif looks like ['elif', ['if', ...]]
            # elif is slightly different than if because how it handles p
            assert len(tree) == 2
            assert not true_false_mode
            assert not res_var

            # Get the if part of the elif
            tree = tree[1]
            assert len(tree) == 3 or len(tree) == 4
            assert not true_false_mode
            assert not res_var

            if p != 'tmp%d' % (depth - 1):
                # This case practically should never happen. Only happens if this was after
                # an "if True:" or "if False:"
                return dfs(tree, p, store_only_if_p_is, tab_depth)
            

            orig_depth = depth
            
            orig_code = original_lines(tree[0].source, tree[0].lineno, tree[0].end_lineno)
            print_original_code(*orig_code, sep='\n', tab_depth=tab_depth)
            
            if isinstance(tree[1], list):
                if store_only_if_p_is:
                    res = dfs(tree[1], p, store_only_if_p_is, tab_depth, true_false_mode = (p, False), res_var=p)
                else:
                    res = dfs(tree[1], p, store_only_if_p_is, tab_depth, true_false_mode = (p, True), res_var=p)
                assert res == p
            else: 
                tmp = dfs(tree[1], p, store_only_if_p_is, tab_depth)
                if store_only_if_p_is:
                    ## print_debug_info(p, '&&=', tmp, tab_depth=tab_depth)
                    LOGIC_AND_ASSIGN(p, tmp, depth, tab_depth)
                else:
                    ## print_debug_info(p, '||= not', tmp, tab_depth=tab_depth)
                    LOGIC_OR_NOT_ASSIGN(p, tmp, depth, tab_depth)
            
            if p == store_only_if_p_is:
                pass # Trivial case
            elif p == (not store_only_if_p_is):
                pass # Trivial case
            else:
                print_extra_info('# Condition', p, '==', store_only_if_p_is, tab_depth=tab_depth)

            if len(tree) <= 4:
                # Main body
                tab_depth += 1
                dfs(tree[2], p, store_only_if_p_is, tab_depth)
                tab_depth -= 1

            if len(tree) == 4:
                # else/elif
                # Reverse current state of p
                dfs(tree[3], p, not store_only_if_p_is, tab_depth)
            
            depth = orig_depth
            return
        
        case 'else':
            # If the tree, elif looks like ['elif', ['if', ...]]
            # So handle via recursive call
            assert len(tree) == 2
            assert not true_false_mode
            assert not res_var
            
            orig_code = original_lines(tree[0].source, tree[0].lineno, tree[0].end_lineno)
            print_original_code(*orig_code, sep='\n', tab_depth=tab_depth)
            
            if p == store_only_if_p_is:
                pass # Trivial case
            elif p == (not store_only_if_p_is):
                pass # Trivial case
            else:
                print_extra_info('# Condition', p, '==', store_only_if_p_is, tab_depth=tab_depth)
            
            tab_depth += 1
            dfs(tree[1], p, store_only_if_p_is, tab_depth, true_false_mode, res_var)
            tab_depth -= 1
            return
        
        case 'or':
            assert len(tree) == 3
            _, a, b = tree
            if not true_false_mode:
                true_false_mode = (True, False)

            true_var, false_var = true_false_mode
            if res_var:
                if isinstance(a, list) and isinstance(b, list):
                    tmp1 = 'tmp%d' % depth
                    depth += 1
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var), res_var = tmp1)
                    assert tmp == tmp1

                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth, (true_var, tmp1), res_var = res_var)
                    assert tmp2 == res_var
                    depth -= 1

                    return res_var
                elif isinstance(a, list):
                    tmp1 = 'tmp%d' % depth
                    depth += 1
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var), res_var = tmp1)
                    assert tmp == tmp1

                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)

                    ## print_debug_info(res_var, '=', true_var, 'if', tmp2, 'else', res_var, tab_depth=tab_depth)
                    SEL_BOOL(res_var, true_var, tmp2, tmp1, depth, tab_depth)
                    depth -= 1
                    return res_var
                elif isinstance(b, list):
                    # Call with reversed order of a and b
                    return dfs([_, b, a], p, store_only_if_p_is, tab_depth, true_false_mode, res_var)
                else:
                    tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                    
                    ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '||', tmp2, 'else', false_var, tab_depth=tab_depth)
                    SEL_OR(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                    return res_var
            else:
                if isinstance(a, list) and isinstance(b, list):
                    res_var = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var))
                    
                    depth += 1
                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth, (true_var, res_var), res_var = res_var)
                    depth -= 1
                    assert tmp2 == res_var

                    return res_var
                elif isinstance(a, list):
                    res_var = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var))

                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                    
                    ## print_debug_info(res_var, '=', true_var, 'if', tmp2, 'else', res_var, tab_depth=tab_depth)
                    depth += 1
                    SEL_BOOL(res_var, true_var, tmp2, res_var, depth, tab_depth)
                    depth -= 1
                    return res_var
                elif isinstance(b, list):
                    # Call with reversed order of a and b
                    return dfs([_, b, a], p, store_only_if_p_is, tab_depth, true_false_mode, res_var)
                else:
                    tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                    
                    res_var = 'tmp%d' % depth
                    
                    ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '||', tmp2, 'else', false_var, tab_depth=tab_depth)
                    SEL_OR(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                    return res_var

        
        case 'and':
            assert len(tree) == 3
            _, a, b = tree
            if not true_false_mode:
                true_false_mode = (True, False)
            
            true_var, false_var = true_false_mode
            if res_var:
                if isinstance(a, list) and isinstance(b, list):
                    # a goes into a fresh tmp, so res_var is only written by the last step
                    tmp1 = 'tmp%d' % depth
                    depth += 1
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var), res_var = tmp1)
                    assert tmp == tmp1

                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth, (tmp1, false_var), res_var = res_var)
                    assert tmp2 == res_var
                    depth -= 1

                    return res_var
                elif isinstance(a, list):
                    tmp1 = 'tmp%d' % depth
                    depth += 1
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var), res_var = tmp1)
                    assert tmp == tmp1

                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)

                    ## print_debug_info(res_var, '=', res_var, 'if', tmp2, 'else', false_var, tab_depth=tab_depth)
                    SEL_BOOL(res_var, tmp1, tmp2, false_var, depth, tab_depth)
                    depth -= 1
                    return res_var
                elif isinstance(b, list):
                    # Call with reversed order of a and b
                    return dfs([_, b, a], p, store_only_if_p_is, tab_depth, true_false_mode, res_var)
                else:
                    tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                    
                    ##print_debug_info(res_var, '=', true_var, 'if', tmp1, '&&', tmp2, 'else', false_var, tab_depth=tab_depth)
                    SEL_AND(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                    return res_var
            else:
                if isinstance(a, list) and isinstance(b, list):
                    res_var = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var))
                    
                    depth += 1
                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth, (res_var, false_var), res_var = res_var)
                    depth -= 1
                    assert tmp2 == res_var

                    return res_var
                elif isinstance(a, list):
                    res_var = dfs(a, p, store_only_if_p_is, tab_depth, (true_var, false_var))

                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)

                    ## print_debug_info(res_var, '=', res_var, 'if', tmp2, 'else', false_var, tab_depth=tab_depth)
                    depth += 1
                    SEL_BOOL(res_var, res_var, tmp2, false_var, depth, tab_depth)
                    depth -= 1
                    return res_var
                elif isinstance(b, list):
                    # Call with reversed order of a and b
                    return dfs([_, b, a], p, store_only_if_p_is, tab_depth, true_false_mode, res_var)
                else:
                    tmp1 = dfs(a, p, store_only_if_p_is, tab_depth)
                    tmp2 = dfs(b, p, store_only_if_p_is, tab_depth)
                    
                    res_var = 'tmp%d' % depth
                    
                    ## print_debug_info(res_var, '=', true_var, 'if', tmp1, '&&', tmp2, 'else', false_var, tab_depth=tab_depth)
                    SEL_AND(res_var, true_var, tmp1, tmp2, false_var, depth, tab_depth)
                    return res_var
            

        case 'not':
            assert len(tree) == 2
            _, a = tree
            orig_depth = depth
            if not true_false_mode:
                true_false_mode = (True, False)
            
            true_var, false_var = true_false_mode
            # Implement not lazily by swapping the mode
            swapped_true_false_mode = (false_var, true_var)

            
            if res_var:
                if isinstance(a, list):
                    tmp1 = dfs(a, p, store_only_if_p_is, tab_depth, swapped_true_false_mode, res_var)
                    assert tmp1 == res_var
                    return res_var
                else:
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth)
                    ## print_debug_info(res_var, '=', false_var, 'if', tmp, 'else', true_var, tab_depth=tab_depth)
                    SEL_BOOL(res_var, false_var, tmp, true_var, depth, tab_depth)
                    return res_var
            else:
                if isinstance(a, list):
                    res_var = dfs(a, p, store_only_if_p_is, tab_depth, swapped_true_false_mode)
                    return res_var
                else:
                    res_var = 'tmp%d' % depth
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth)
                    ## print_debug_info(res_var, '=', false_var, 'if', tmp, 'else', true_var, tab_depth=tab_depth)
                    SEL_BOOL(res_var, false_var, tmp, true_var, depth, tab_depth)
                    return res_var
        
        case 'function':
            node, *args = tree
            func_def = scripts[node.source].split('\n')[node.lineno - 1]

            orig_depth = depth

            if node.source in safe_functions:
                if isinstance(res_var, list):
                    # Several return values: compute into fresh tmps, copy at the end
                    my_res = ['tmp%d' % (depth + i) for i in range(len(res_var))]
                    depth += len(res_var)
                else:
                    my_res = 'tmp%d' % depth
                    depth += 1

                call_args = []
                for arg in args[0]:
                    if isinstance(arg, list):
                        tmp = dfs(arg, p, store_only_if_p_is, tab_depth)
                        call_args.append(tmp)
                        depth += 1
                    else:
                        tmp = dfs(arg, p, store_only_if_p_is, tab_depth)
                        call_args.append(tmp)

                
                print_extra_info(tab_depth=tab_depth) # newline
                print_extra_info('# Inlining function call', my_res,'=', func_def[4:].split('(')[0], '(', *call_args, ')', tab_depth=tab_depth)
                
                inline_tree, number_of_extra_variables = handle_call_inline(node, call_args, my_res, depth)
                depth += number_of_extra_variables

                ret = dfs(inline_tree, True, True, tab_depth + 1)
                assert ret == my_res
                
                if isinstance(res_var, list):
                    for target, value in zip(res_var, my_res):
                        ASSIGN(target, value, depth, tab_depth + 1)
                    print_extra_info('# end of inlined function call.', tab_depth=tab_depth)
                    depth = orig_depth
                    return res_var
                elif res_var:
                    ASSIGN(res_var, my_res, depth, tab_depth + 1) 
                    print_extra_info('# end of inlined function call.', tab_depth=tab_depth)
                    depth = orig_depth
                    return res_var
                else:
                    print_extra_info('# end of inlined function call.', tab_depth=tab_depth)
                    depth = orig_depth
                    return my_res
            else:
                hidden = node.source in hidden_functions#
                if not hidden: 
                    print_extra_info('# reached unsafe function', func_def, tab_depth=tab_depth)
                else:
                    pass
                    #tab_depth -= 1

                if not res_var:
                    res_var = 'tmp%d' % depth

                call_args = []
                for arg in args[0]:
                    if isinstance(arg, list):
                        tmp = dfs(arg, p, store_only_if_p_is, tab_depth)
                        call_args.append(tmp)
                        depth += 1
                    else:
                        tmp = dfs(arg, p, store_only_if_p_is, tab_depth)
                        call_args.append(tmp)
                
                if not hidden:
                    print_extra_info(tab_depth=tab_depth) # newline
                    print_extra_info('# Inlining unsafe function call', res_var,'=', func_def[4:].split('(')[0], '(', *call_args, ')', tab_depth=tab_depth)
                
                    inline_tree, number_of_extra_variables = handle_call_inline(node, call_args, res_var, depth, hidden=False)
                else:
                    inline_tree, number_of_extra_variables = handle_call_inline(node, call_args, res_var, depth, hidden=True)
                
                depth += number_of_extra_variables
                
                
                if not hidden:
                    ret = dfs(inline_tree, True, True, tab_depth + 1)
                else:
                    ret = dfs(inline_tree, True, True, tab_depth)
                assert ret == res_var
                
                if not hidden:
                    print_extra_info('# end of inlined unsafe function call.', tab_depth=tab_depth)
                depth = orig_depth
                return res_var
        
        case 'internal_function':
            assert res_var
            node, *args = tree
            
            orig_depth = depth

            call_args = []
            for arg in args[0]:
                if isinstance(arg, list):
                    tmp = dfs(arg, p, store_only_if_p_is, tab_depth)
                    call_args.append(tmp)
                    depth += 1
                else:
                    tmp = dfs(arg, p, store_only_if_p_is, tab_depth)
                    call_args.append(tmp)

            globals()[node.source](res_var, *call_args, depth, tab_depth)

            depth = orig_depth
            return res_var

        case 'return':
            assert len(tree) == 2
            _, a = tree
            orig_depth = depth
            if res_var:
                if isinstance(a, list):
                    tmp1 = dfs(a, p, store_only_if_p_is, tab_depth, true_false_mode, res_var)
                    assert tmp1 == res_var
                    return res_var
                else:
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth)
                    ASSIGN(res_var, tmp, depth, tab_depth)
                    return res_var
            else:
                if isinstance(a, list):
                    res_var = dfs(a, p, store_only_if_p_is, tab_depth, true_false_mode)
                    return res_var
                else:
                    tmp = dfs(a, p, store_only_if_p_is, tab_depth)
                    return tmp

    assert False

def constant_value(node):
    """The value of a constant like 2.0, -2.0 or True, otherwise None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (bool, int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        return -node.operand.value
    return None

def split_main(tree):
    """Split the main script into its initial values and the per-frame loop.

        timer_delay = 0.1     # before the loop: constants only, become the declarations
        while True:           # the loop body: runs every frame, becomes the proxies
            ...

    A script without the loop is all loop body, with no initial values."""
    statements = [node for node in tree.body if not isinstance(node, ast.FunctionDef)]
    last = tree.body[-1] if tree.body else None
    if not (isinstance(last, ast.While) and constant_value(last.test) is True and not last.orelse):
        return {}, statements
    init = tree.body[:-1]
    initial_values = {}
    for node in init:
        if isinstance(node, ast.FunctionDef):
            continue # registered by register_script_functions
        ok = (isinstance(node, ast.Assign) and len(node.targets) == 1
              and isinstance(node.targets[0], ast.Name) and constant_value(node.value) is not None)
        assert ok, f'line {node.lineno}: before `while True:` only `def` and `name = constant` are allowed'
        initial_values[node.targets[0].id] = constant_value(node.value)
    return initial_values, last.body

def register_script_functions(tree, script_name):
    """Functions defined with `def` in the script work like @register_safe_function ones."""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            assert not node.decorator_list, f'line {node.lineno}: decorators are not supported'
            register_source(node.name, ast.get_source_segment(scripts[script_name], node))

def parse(script_name):
    tree = ast.parse(scripts[script_name])
    label_tree(tree, script_name)
    register_script_functions(tree, script_name)
    initial_values, loop_body = split_main(tree)
    # Convert every statement of the per-frame loop
    full_list = [NodeMetadata('body', None, None, script_name)] + [node_to_list(node) for node in loop_body]
    return full_list, initial_values

def vmt_number(value):
    """A number as the VMT should see it: 1 -> 1.0, True -> 1.0"""
    return str(float(value))

def make_vmt(initial_values, shader='UnlitGeneric'):
    """The .vmt text: a declaration for every variable and constant used, then the proxies.
    The original code is kept as // comments."""
    variables = {}   # name without $ -> initial value as text
    vectors = set()  # variables that hold a vector

    for fname, params in VMT_CALLS:
        for param, arg in params:
            if isinstance(arg, str):
                name, *index = arg.split('[')   # 'tmp0[1]' reads one component of vector tmp0
                if index:
                    vectors.add(name)
                variables.setdefault(name, None)
            else:
                variables[vmt_number(arg)] = vmt_number(arg)    # constants are named after their value
        if fname == 'PlayerPosition':
            vectors.add(dict(params)['resultVar'])

    for name, value in initial_values.items():
        assert name not in vectors, f'{name} is a vector and cannot have an initial value'
        variables[name] = vmt_number(value)
    for name in vectors:
        variables[name] = '[0.0 0.0 0.0]'

    def sort_key(name):
        # user variables first, then the compiler's temporaries, then the constants
        if name[:1].isdigit() or name[:1] == '-': return (2, float(name), name)
        if name.startswith('tmp') and name[3:].isdigit(): return (1, int(name[3:]), name)
        return (0, 0, name)

    lines = [f'"{shader}"', '{']
    for name in sorted(variables, key=sort_key):
        value = variables[name] if variables[name] is not None else '0.0'
        lines.append(f'\t"${name}" "{value}"')
    lines += ['', '\tProxies', '\t{']
    for color, kind, text in OUTPUT:
        # Only the proxies and the original code. The rest is in the --debug view
        if kind == 'proxy':
            lines.append('\t\t' + text)
        elif kind == 'code' and text.strip():
            indent = text[:len(text) - len(text.lstrip())]
            lines.append('\t\t' + indent + '// ' + text.lstrip())   # // at the same depth as the code
        elif kind == 'code':
            lines.append('')
    lines += ['\t}', '}', '']
    return '\n'.join(lines)

def print_debug_view():
    """The coloured view: original code in green, steps in white, notes in blue, proxies in red."""
    init(autoreset=True)
    for color, kind, text in OUTPUT:
        print(f'{color}{text}')

# Usage:
#   python vmt_compiler.py < speedo.py > main.vmt      the .vmt, with // comments
#   python vmt_compiler.py --debug < speedo.py         the coloured view
# Without input on stdin, the example script above is compiled.
debug = '--debug' in sys.argv[1:]
if not sys.stdin.isatty():
    scripts['main.py'] = sys.stdin.read()

tree, initial_values = parse('main.py')
assert len(tree) > 1, 'the script has nothing to compile'
dfs(tree)
if debug:
    print_debug_view()
else:
    sys.stdout.write(make_vmt(initial_values))
