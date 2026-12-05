from binaryninja.demangle import demangle_any
from binaryninja.demangle import DemanglerConfig
config = None

def demangle_name(bv, function_name):
    global config
    if config is None:
        config = DemanglerConfig().for_binary_view(bv)
    result  = demangle_any(function_name, config)
    if not result:
        name = function_name
    else:
        _ , name = result
    return name
