import ast
from pathlib import Path
from types import SimpleNamespace as NS
s=Path('farolin_sales_dashboard/expiry.py').read_text(encoding='utf8');tree=ast.parse(s)
base={}
class Parent:
 def get_values(self): return {'farolin_ai_prompt':'SALES_UNCHANGED'}
 def set_values(self): pass
class Params:
 def sudo(self): return self
 def get_param(self,key): return base.get(key)
 def set_param(self,key,value): base[key]=value
nodes=[n for n in tree.body if isinstance(n,ast.Assign) and any(getattr(t,'id','')=='DEFAULT_EXPIRY_PROMPT' for t in n.targets)]
nodes += [n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='FarolinExpiryAISettings']
ns={'models':NS(TransientModel=Parent),'api':NS(model=lambda x:x),'fields':NS(Text=lambda **kw:None)}
exec(compile(ast.Module(body=nodes,type_ignores=[]),'<settings>','exec'),ns)
x=ns['FarolinExpiryAISettings']();x.env={'ir.config_parameter':Params()}
assert x.get_values()['farolin_expiry_ai_prompt']==ns['DEFAULT_EXPIRY_PROMPT']
x.farolin_expiry_ai_prompt='EXPIRY_ONLY';x.set_values()
assert x.get_values()['farolin_expiry_ai_prompt']=='EXPIRY_ONLY'
assert x.get_values()['farolin_ai_prompt']=='SALES_UNCHANGED'
assert 'farolin_sales_dashboard.ai_prompt' not in base
x.farolin_expiry_ai_prompt='';x.set_values()
assert x.get_values()['farolin_expiry_ai_prompt']==ns['DEFAULT_EXPIRY_PROMPT']
print('Expiry prompt settings: save/load, independent sales prompt and empty reset passed')
