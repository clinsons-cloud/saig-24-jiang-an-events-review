#!/usr/bin/env python3
"""江岸行笺 24 号 · 只在本机提供两个静态入口和预设主题的讲稿接口。"""
from pathlib import Path
import argparse, json, os, re, stat, sys, threading, time, urllib.error, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = Path(__file__).resolve().parent
PAGE = HOME / '江岸行笺.html'
ENV = HOME.parent / '.env' if HOME.name == '02_现场演示' and HOME.parent.name == '24号订单' else HOME / '.env'
UPSTREAM = 'https://llm.markyin.com/v1'
AUDIENCES = {'family':'带孩子的家庭，像一起做个小游戏，用孩子听得懂的话',
             'design':'建筑爱好者，聚焦材料、平面和空间感，让人仔细看',
             'visitor':'第一次到汉口的游客，少用术语，用街角的一次发现引人入胜'}
FACTS = {
 'brick':('红砖修缮','巴公房子保留了清水红砖墙。修缮时，工匠逐块查验，手工清缝、拼色。','比较两条砖缝的颜色和宽度，不触摸墙体。'),
 'life':('老街生活','巴公房子原为公寓，修缮后作为酒店重新开放。','比较窗、入口与街道的关系，用一句话说出用途的变化。'),
 'shape':('建筑造型','巴公房子的平面呈三角形。站在街角看，转角让人联想到船头。','用手势比出两道墙的夹角，在纸上补出第三条边。')
}
FORMAT_PROMPTS={
 'walk':'沿公共街面观察一栋建筑的门、窗或转角，不挡路，不拍路人的脸。',
 'craft':'用圆头剪刀和纸做窗花，体会纹样里的对称和留白。',
 'photo':'取景时比较全景、中景和细节，避开路人正脸。',
 'rubbing':'只用自制纹样板做桌面拓印，不拓真实建筑或文物。',
 'reading':'共读一段自备文字，记录出处，用自己的话交流，不编造原文。',
 'tea':'两份干茶只作自愿观察和闻香，不饮用。过敏者用图片。',
 'paint':'选择两个主色和一个轮廓，画一张街角明信片。',
 'share':'借自有物件分享一个江岸故事，个人回忆与可核实事实分开。',
 'general':'选择一个身边的文化细节，在卡片上画下来，向同伴说明自己的想法。'
}
class Unavailable(Exception):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def config():
    if not ENV.exists():return '', 'qwen3.8-flash'
    s=ENV.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>32768:raise Unavailable()
    if os.name=='posix' and (s.st_uid!=os.getuid() or stat.S_IMODE(s.st_mode)!=0o600):raise Unavailable()
    parts={}
    for line in ENV.read_text('utf-8-sig').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):continue
        k,sep,v=line.partition('=')
        if not sep or k.strip() in parts:raise Unavailable()
        parts[k.strip()]=v.strip().strip('"\'')
    if parts.get('SAIG_BASE_URL',UPSTREAM).rstrip('/')!=UPSTREAM:raise Unavailable()
    key=parts.get('SAIG_API_KEY','');model=parts.get('SAIG_MODEL','qwen3.8-flash')
    if key and not re.fullmatch(r'[!-~]{8,512}',key):raise Unavailable()
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,60}',model) or model==key:raise Unavailable()
    return key,model

def speak(profile,topic,place,model,key):
    if topic in FACTS:
        name,truth,action=FACTS[topic]
    else:
        name='江岸文化体验';truth=FORMAT_PROMPTS[topic];action='围绕给出的活动说明做一件两人能共同完成的小事。'
    room=place=='room'
    guidance='现在是室内活动。只用纸、笔、手势和口头想象，不要让人去街口或观察眼前的建筑。' if room else '只在已确认的安全停留处进行活动，不让人移动或接触建筑。'
    notes=('你是武汉江岸小型活动的现场主持。为指定听众写一段自然口语。仅返回JSON对象，包含三个字符串字段。'
           'question 是开场问句，30字以内，以中文问号结束。action 是一个可以立刻照做的互动动作，45字以内。'
           'finish 是邀请同伴回应的一句话，35字以内。每项超过5字。'
           '只提问、引导和邀请，不复述史实，不新增名称、人物、传说、年份或具体数字。不要引用、联系方式、网址、Markdown 或夸张修饰。')
    prompt={'听众':AUDIENCES[profile],'主题':name,'限定素材':truth,'参考动作':action,'场地限制':guidance}
    data={'model':model,'messages':[{'role':'system','content':notes},{'role':'user','content':json.dumps(prompt,ensure_ascii=False)}],
          'max_tokens':360,'temperature':0.4}
    if model.startswith('qwen'):data['enable_thinking']=False
    if model=='qwen3.8-flash':data['reasoning_effort']='none'
    req=urllib.request.Request(UPSTREAM+'/chat/completions',data=json.dumps(data,ensure_ascii=False).encode('utf-8'),method='POST',
                               headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=17) as r:
        ans=json.loads(r.read(65536))
    raw=ans['choices'][0]['message']['content'].strip()
    if not isinstance(raw,str) or len(raw)>1200 or key in raw:raise ValueError()
    raw=re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$','',raw,flags=re.I)
    obj=json.loads(raw)
    if not isinstance(obj,dict) or set(obj)!={'question','action','finish'}:raise ValueError()
    for field,x in obj.items():
        if not isinstance(x,str) or not 4<=len(x.strip())<=95 or not re.search('[一-龥]',x):raise ValueError()
        if re.search(r'[<>#@\\\r\n]|[0-9]{3,}|https?:|报名|扫码|电话|触摸墙|翻越|私闯|拍路人|最正宗|绝对安全|添加微信|AI助手|免费领取',x,re.I):raise ValueError()
        if room and re.search(r'走到街|走出|抬头看楼|眼前这栋|到对面|上街',x):raise ValueError()
    if not re.search(r'[?？]',obj['question']):raise ValueError()
    return dict(model=model,identity='saig24',lines=obj,source=truth)

def send_json(handler,status,payload):
    body=json.dumps(payload,ensure_ascii=False).encode('utf-8')
    handler.send_data(status,body,'application/json; charset=utf-8')

gate=threading.Lock()
last_call=0
class App(BaseHTTPRequestHandler):
    server_version='JiangAn24/2'
    sys_version=''
    def setup(self):
        super().setup()
        self.connection.settimeout(12)
    def log_message(self,*args):pass
    def send_data(self,status,data,mime):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(data)
    def origin(self):
        return '127.0.0.1:'+str(self.server.server_address[1])
    def matches(self):
        return self.headers.get('Host')==self.origin()
    def do_HEAD(self):self.do_GET()
    def do_GET(self):
        if not self.matches():return send_json(self,403,{'error':'仅允许本机访问'})
        if self.path in ('/','/index.html'):
            return self.send_data(200,PAGE.read_bytes(),'text/html; charset=utf-8')
        if self.path=='/api/status':
            return send_json(self,200,{'identity':'saig24','ready':bool(self.server.key),'model':self.server.model if self.server.key else ''})
        if self.path=='/favicon.ico':return self.send_data(204,b'','image/x-icon')
        return send_json(self,404,{'error':'没有此资源'})
    def do_POST(self):
        global last_call
        if not self.matches() or self.headers.get('Origin')!='http://'+self.origin():
            return send_json(self,403,{'error':'只接受从本机助手发起的操作'})
        if self.path!='/api/speak':return send_json(self,404,{'error':'没有此接口'})
        if self.headers.get_content_type()!='application/json' or self.headers.get('Transfer-Encoding'):
            return send_json(self,415,{'error':'请输入规定选项'})
        try:
            n=int(self.headers['Content-Length'])
            if n<1 or n>320:raise ValueError()
            args=json.loads(self.rfile.read(n))
            if not isinstance(args,dict) or set(args)!={'profile','topic','place'}:raise ValueError()
            if args['profile'] not in AUDIENCES or args['topic'] not in set(FACTS)|set(FORMAT_PROMPTS) or args['place'] not in ('room','normal'):raise ValueError()
        except (TypeError,ValueError,KeyError,UnicodeError):
            return send_json(self,400,{'error':'仅允许内置听众、主题和场地选项'})
        if not self.server.key:return send_json(self,503,{'error':'未配置赛事模型，可继续用本地带队提问'})
        if not gate.acquire(blocking=False):return send_json(self,429,{'error':'上一张卡还在生成，请稍候'})
        try:
            if time.monotonic()-last_call<1:return send_json(self,429,{'error':'请稍等一秒再试'})
            last_call=time.monotonic()
            result=speak(**args,model=self.server.model,key=self.server.key)
            return send_json(self,200,result)
        except urllib.error.HTTPError as e:
            msg='赛事服务暂时无法使用，请检查权限或额度' if e.code in (401,403,429) else '赛事服务未返回可用结果，请稍后重试'
            return send_json(self,502,{'error':msg})
        except (OSError,TimeoutError,urllib.error.URLError):
            return send_json(self,502,{'error':'赛事服务未连接，仍可用本地提问'})
        except (KeyError,ValueError,IndexError,AttributeError,TypeError):
            return send_json(self,502,{'error':'本次生成没有通过内容核对。请重试或使用本地带队提问。'})
        finally:gate.release()

def main():
    ap=argparse.ArgumentParser(description='24号江岸行笺本机助手')
    ap.add_argument('--port',type=int,default=8724)
    ap.add_argument('--open',action='store_true')
    arg=ap.parse_args()
    if not 1024<=arg.port<65536 or not PAGE.is_file() or PAGE.is_symlink():sys.exit('请保留原目录，核对页面和端口后再启动。')
    url='http://127.0.0.1:'+str(arg.port)+'/'
    try:key,model=config()
    except (OSError,ValueError,UnicodeError,Unavailable):sys.exit('私有配置无效。检查文件权限、接口地址与模型名。')
    try:server=ThreadingHTTPServer(('127.0.0.1',arg.port),App)
    except OSError:
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect).open(url+'api/status',timeout=2) as r:
                if json.loads(r.read(500)).get('identity')=='saig24':
                    print('本机服务已在运行',url)
                    if arg.open:webbrowser.open(url)
                    return
        except (OSError,ValueError,AttributeError):pass
        sys.exit('端口不可用。请核对 8724 占用或改用单文件离线版。')
    with server:
        server.key,server.model=key,model
        print('江岸行笺',url,'· 本机已读配置，点击生成后检查模型回执' if key else '· 未配置模型，可用本地功能',flush=True)
        if arg.open:webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()

