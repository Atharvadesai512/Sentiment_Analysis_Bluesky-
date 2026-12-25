from pathlib import Path
import re, textwrap, hashlib, json, math
from audit import audit,read,root,out
from PIL import Image,ImageDraw,ImageFont
from docx import Document
from docx.shared import Pt,Mm,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as A
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT

rows=audit()
lines=(out/'study.txt').read_text(encoding='utf8').splitlines()
title,abstract,keys,ack=[next(x[len(k):] for x in lines if x.startswith(k)) for k in ('TITLE ','ABSTRACT ','KEYS ','ACK ')]
body=[s for s in lines if s and not s.startswith(('TITLE ','ABSTRACT ','KEYS ','ACK '))]
refs=[x.split('|') for x in (out/'references.txt').read_text(encoding='utf8').splitlines()]
assert list(dict.fromkeys(map(int,re.findall(r'\[(\d+)\]',' '.join(s for s in body if not s.startswith('+'))))))==list(range(1,len(refs)+1))
labels={'vader':'VADER','roberta':'RoBERTa','timestral':'Timestral','chronos2':'Chronos-2','ridge':'Ridge','last_value':'Last value','linear':'Logistic regression','bilstm_saved':'BiLSTM','qwen':'Qwen3.5-0.8B'}
table={}
table['literature']=('What the closest studies vary', [29,56,80],[
 ['Study','Main comparison','Question left for this study'],
 ['Moreo and Sebastiani [2]','Estimators of sentiment class proportions','Does historical sample size affect a future signed mean?'],
 ['Sattar et al. [9]','Aspect and topic predictors','What changes if only the number of input labels varies?'],
 ['Man et al. [10]','Responses to event context','How well does a fixed numerical history predict the next sample?'],
 ['Su et al. [11]','Forecasts around events and interactions','Does persistence benefit from a larger input sample?'],
 ['Stan et al. [12]','Reconstruction from sparse news','How many comparisons survive without imputation?']])
table['cohorts']=('Evidence used in the study', [44,56,65],[
 ['Dataset','Observation unit','Role'],
 ['TweetEval','12,284 labeled tweets','Classifier benchmark'],
 ['Archive, Dec 3–7','90 hours per query','Observed forecast errors'],
 ['Pilot, Dec 11–15','120 hours per query','Topic selection and feasibility'],
 ['Extension, Dec 18–20','72 hours per query','84 matched cases across three queries']])
bench=read(root/'results/tables/exploratory/main/table2.csv')
table['benchmark']=('TweetEval sentiment test results', [76,44,45],[['Classifier','Accuracy','Macro F1']]+[[labels[m],f"{float(b['accuracy']):.3f}",f"{float(b['macro_f1']):.3f}"] for m in ['vader','linear','bilstm_saved','roberta','qwen'] for b in bench if b['model']==m])
pilot=read(root/'paper/support/pilot_feasibility.csv')
table['pilot']=('Potential comparisons per overlapping pilot period in December 2026', [39,42,42,42],[['Topic','Dec 11–13','Dec 12–14','Dec 13–15']]+[[t.capitalize()]+[r['potential_comparisons'] for r in pilot if r['topic']==t] for t in ['news','game','work','weather','life','art']])
def fmt(v,n=5):return f'{v:.{n}f}'.replace('-','−')
def models(r):return [labels[r[k]] for k in ['classifier','method']]
table['errors']=('Weather MAE on the same 44 hours per comparison',[31,31,26,26,25,26],[['Classifier','Model','Six','Twelve','Gain (%)','W/T/L']]+[models(r)+[fmt(r['mae6']),fmt(r['mae12']),fmt(r['percent'],2),f"{r['wins']}/{r['ties']}/{r['losses']}"] for r in rows])
table['robust']=('Paired MAE reduction by weighting and date omission', [30,31,26,26,26,26],[['Classifier','Model','Hourly','Daily','Min.','Max.']]+[models(r)+[fmt(r[k]) for k in ('delta','equal_day','leave_min','leave_max')] for r in rows])
notes={'errors':'Gain is the percentage reduction from six-post MAE using unrounded values. W/T/L counts hours when twelve posts won, tied or lost.','pilot':'Each period allows at most 47 comparisons after initialization. Overlapping slices reuse pilot records.','robust':'Hourly gives each target equal weight. Daily gives each date equal weight. Min. and max. omit one date at a time. Positive values favor twelve posts.'}
from verify_extension import audit_extension,C,M
from statistics import mean
latest=audit_extension()
availability=read(out/'coverage_audit.csv')[:6]
table['availability']=('Coverage by topic in the three-day extension',[35,25,25,26,27,27],[['Query','Usable','Valid','Cases','Dec 19','Dec 20']]+[[r['topic'].capitalize()]+[r[k] for k in ['usable','windows','cases','dec19','dec20']] for r in availability])
notes['availability']='Usable counts hours out of 72. Valid counts complete windows before initialization. The last two columns split the test cases by UTC date.'
pairs=[latest['all',c,m] for c in C for m in M]
table['fresh']=('MAE for 84 matched topic-hours in the extension',[31,31,26,26,25,26],[['Classifier','Model','Six','Twelve','Gain (%)','W/T/L']]+[models(r)+[fmt(r['mae6']),fmt(r['mae12']),fmt(r['percent'],2),f"{r['wins']}/{r['ties']}/{r['losses']}"] for r in pairs])
notes['fresh']='Each case has equal weight. A positive gain favors twelve. W/T/L counts lower, equal and higher absolute errors at twelve inputs.'
table['contrast']=('MAE reduction by query and with equal topic weights',[30,30,26,26,26,27],[['Classifier','Model','News','Work','Game','Equal']]+[models(r)+[fmt(x,4) for x in (*a,mean(a))] for r in pairs for a in [[latest[t,r['classifier'],r['method']]['delta'] for t in ('news','work','game')]]])
notes['contrast']='Reduction equals six-input MAE minus twelve-input MAE. Equal gives the same weight to each of the three queries with forecasts. This is a post hoc check.'
table['rmse']=('Weather RMSE and MAE relative to persistence',[30,30,26,26,26,27],[['Classifier','Model','RMSE 6','RMSE 12','Ratio 6','Ratio 12']]+[models(r)+[fmt(r['rmse6']),fmt(r['rmse12'])]+[fmt(r[k]/next(v[k] for v in rows if v['classifier']==r['classifier'] and v['method']=='last_value'),3) for k in ('mae6','mae12')] for r in rows])
notes['rmse']='Each ratio divides model MAE by persistence MAE for the same classifier and input budget. Values below one favor the model.'
def chart():
    W=1760
    ink='#142838'; green='#006B63'; red='#A23A19'; soft='#D6DEE4'
    def txt(x,y,t,size=40,b=False,anc='lm',color=ink):
        font=ImageFont.truetype('C:/Windows/Fonts/'+('arialbd.ttf' if b else 'arial.ttf'),size)
        dr.text((x,y),str(t),font=font,fill=color,anchor=anc)
    img=Image.new('RGB',(W,862),'white');dr=ImageDraw.Draw(img)
    daily=read(out/'day_audit.csv')
    for i,c in enumerate(['vader','roberta']):
        x=310+i*745
        txt(x+258,44,labels[c],46,True,'mm')
        for j,m in enumerate(['timestral','chronos2','ridge','last_value']):
            y=182+j*132
            if i==0:txt(0,y,labels[m],44,True)
            for h,d in enumerate(['04','05','06','07']):
                if j==0:txt(x+68+h*137,111,'Dec '+str(int(d)),33,False,'mm')
                r=next(a for a in daily if a['method']==m and a['classifier']==c and a['day'].endswith(d))
                val=float(r['delta']); xc=x+h*137
                level=min(1,abs(val)/.07)
                base=(0,104,95) if val>0 else (161,51,18)
                fill=tuple(int(245-(245-q)*level) for q in base)
                dr.rectangle((xc,y-43,xc+131,y+81),fill=fill)
                txt(xc+66,y+20,f'{val*1000:+.1f}'.replace('-','−'),38,True,'mm','white' if level>.68 else ink)
                if j==3:txt(xc+66,706,'n='+r['n'],35,False,'mm')
    txt(5,796,'Mean error reduction × 1,000',40,True)
    for x,col,t in [(680,green,'Twelve better'),(1190,red,'Six better')]:
        dr.rectangle((x,777,x+43,819),fill=col);txt(x+58,799,t,39)
    img.save(out/'daily.png',dpi=(450,450))
    img=Image.new('RGB',(W,640),'white');dr=ImageDraw.Draw(img)
    hours=[r for r in read(root/'experiments/pilot_coverage/hourly.csv') if r['topic']=='weather']
    for k in range(2):
        sub=hours[24*k:24*k+72]
        y=110+k*244
        txt(0,y-64,'Dec '+('11–13' if k==0 else '12–14')+'   /   68 of 72 hours qualify',42,True)
        txt(1742,y-64,str([0,16][k])+' comparisons',43,True,'rm',green if k else ink)
        flags=[int(r['usable'])>=12 and r['status']=='complete' for r in sub]
        n=0
        for i,ok in enumerate(flags):
            x=15+24*i
            dr.rectangle((x,y,x+19,y+54),fill=soft if ok else red)
            if i>=24 and all(flags[i-24:i+1]):
                dr.rectangle((x,y+64,x+19,y+99),fill=ink if n==0 else green)
                n+=1
        assert n==[1,17][k]
    for x,col,t in [(15,soft,'Eligible hour'),(420,red,'Gap'),(705,ink,'First example'),(1200,green,'Comparison')]:
        dr.rectangle((x,540,x+38,578),fill=col);txt(x+56,560,t,40)
    img.save(out/'coverage.png',dpi=(450,450))
chart()
figs={'coverage':('coverage.png','Weather in the pilot. Each upper strip shows 72 hours in order. The lower marks show complete windows. The first initializes ridge.'),'effects':('daily.png','Weather error reduction by date and model. Each cell shows the mean of six-post error minus twelve-post error in thousandths. Color intensity saturates at 70.')}
def refline(r):
    a,b=r
    return a+(' [Online]. Available: '+b if b.startswith('http') else ' doi: '+b+'.')
eq={'score':'s(c,t,k) = (1/k) Σᵣ z(c,t,r),    r = 1, …, k.      y(c,t) = s(c,t,12).',
'ridge':'min over b, w    Σᵢ [yᵢ − b − wᵀxᵢ]² + 10 ‖w‖²,    i ∈ T.',
'delta':'d(t) = e(6,t) − e(12,t).       Δ = (1/N) Σₜ d(t).'}


def texstr(s):
    for a,b in [('−','$-$'),('–','--'),('⁻¹²',r'$^{-12}$'),('“',"\x60\x60"),('”',"''"),('’',"'"),('‘',"\x60"),('%',r'\%'),('±',r'$\pm$'),('×',r'$\times$'),('Δ',r'$\Delta$')]:s=s.replace(a,b)
    return re.sub(r' \[(\d+)\]',lambda m:r'~\cite{r'+m[1]+'}',s)
def texpaper():
    equations={'score':r's_{c,t,k}=\frac{1}{k}\sum_{r=1}^{k}z_{c,t,r},\quad y_{c,t}=s_{c,t,12}.',
        'ridge':r'\min_{b,w}\sum_{i\in T}(y_i-b-w^\top x_i)^2 +10\lVert w\rVert_2^2,',
        'delta':r'd_t=e_{6,t}-e_{12,t},\qquad\Delta=N^{-1}\sum_{t=1}^{N}d_t.'}
    doc=[r'\documentclass[conference]{IEEEtran}',r'\usepackage{amsmath,amssymb,graphicx,booktabs,url}',r'\urlstyle{same}',r'\emergencystretch=1.5em',r'\begin{document}',r'\title{'+title+'}',r'\author{\IEEEauthorblockN{Anonymous manuscript for review}}',r'\maketitle',r'\begin{abstract}'+texstr(abstract)+r'\end{abstract}',r'\begin{IEEEkeywords}'+keys+r'\end{IEEEkeywords}']
    doc.insert(2,r'''% Use TeX Gyre Termes under XeLaTeX. Standard IEEEtran defaults apply under pdfLaTeX.
\ifdefined\XeTeXversion
\usepackage{fontspec}
\setmainfont{texgyretermes-regular.otf}[BoldFont=texgyretermes-bold.otf,ItalicFont=texgyretermes-italic.otf,BoldItalicFont=texgyretermes-bolditalic.otf]
\fi''')
    for s in body:
        if s.startswith('+'):continue
        if s.startswith('# '):doc.append(r'\section{'+s[2:]+'}')
        elif s.startswith('## '):doc.append(r'\subsection{'+s[3:]+'}')
        elif s.startswith('='):doc.append(r'\begin{equation}'+equations[s[1:]]+r'\end{equation}')
        elif s.startswith('@'):
            key=s[1:]
            if key in ['literature','cohorts','benchmark']:continue
            tt,w,vals=table[key]
            cols={'pilot':'lrrr','availability':'lrrrrr'}.get(key,'llrrrr')
            doc += [r'\begin{table}[!ht]',r'\centering\caption{'+texstr(tt)+'}',r'\footnotesize\setlength{\tabcolsep}{2.6pt}',r'\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}'+cols+r'@{}}\toprule']
            for i,row in enumerate(vals):
                doc.append(' & '.join(map(texstr,row))+r'\\'+(r'\midrule' if i==0 else ''))
            doc += [r'\bottomrule\end{tabular*}',r'\par\smallskip\raggedright '+texstr(notes[key]),r'\end{table}']
        elif s.startswith('!'):
            f,cap=figs[s[1:]]
            doc += [r'\begin{figure}[!ht]\centering',r'\includegraphics[width=\columnwidth]{'+f+'}',r'\caption{'+texstr(cap)+'}',r'\end{figure}']
        else:
            if s.startswith('We recovered all'):s='Table V gives the coverage by topic. '+s
            if s.startswith('Timestral had the lowest case'):s='Table VI summarizes the later period. '+s
            if s.startswith('The average conceals'):s='Table VII shows the effect of topic weighting. '+s
            if s.startswith('The pilot provides'):s='The December 11–15 pilot screened twelve terms, retaining the six with at least 84 of 120 qualifying hours. We examined all three overlapping 72-hour slices beginning at midnight, restarting the history in each. '+s
            if s.startswith('The December 11'):s+=' Table I reports the full comparison. Fig. 1 shows the placement of the gaps.'
            if s.startswith('Timestral had'):s='Table II reports both budgets for all four models. '+s
            if s.startswith('December 4,'):s='Fig. 2 shows the daily pattern. '+s
            if s.startswith('RMSE gives'):s='Table IV shows the effect of changing the loss. '+s
            if s.startswith('Removing a single'):s='Table III compares weighting and omission checks. '+s
            if s.startswith('The archive contains'):s=s.replace('to within 0.000000000001','within a tolerance of 10⁻¹²')
            doc.append(texstr(s)+'\n')
    doc += [r'\section*{Acknowledgment}',texstr(ack),r'\begin{thebibliography}{99}']
    for n,(desc,loc) in enumerate(refs,1):
        doc.append(r'\bibitem{r'+str(n)+'} '+texstr(desc)+(' [Online]. Available: ' if loc.startswith('http') else ' doi: ')+r'\url{'+loc+'}.')
    doc += [r'\end{thebibliography}',r'\end{document}']
    (out/'Bluesky-IEEE.tex').write_text('\n'.join(doc),encoding='utf8')
texpaper()


def addxml(obj,tag,**att):
    el=OxmlElement('w:'+tag)
    for k,v in att.items():el.set(qn('w:'+k),str(v))
    obj.append(el)
    return el
def field(p,instr):
    f=addxml(p._p,'fldSimple',instr=instr)
    return f
def stylep(p,sz=12,b=False,center=False,before=0,after=12,line=1.5,keep=False):
    if center:p.alignment=A.CENTER
    f=p.paragraph_format
    f.line_spacing=line
    f.space_before=Pt(before);f.space_after=Pt(after)
    f.keep_with_next=keep; f.widow_control=True
    for r in p.runs:
        r.font.name='Times New Roman';r.font.size=Pt(sz);r.bold=b;r.font.color.rgb=RGBColor.from_string("000000")
    return p
def margins(s,fmt):
    s.page_width=Mm(210);s.page_height=Mm(297)
    s.left_margin=Mm(30);s.right_margin=Mm(15);s.top_margin=Mm(15);s.bottom_margin=Mm(15)
    s.footer_distance=Mm(7)
    s.different_first_page_header_footer=True
    s.footer.is_linked_to_previous=False
    p=s.footer.paragraphs[0];p.alignment=A.CENTER;field(p,'PAGE')
    s.first_page_footer.is_linked_to_previous=False
    addxml(s._sectPr,'pgNumType',fmt=fmt,start=1)
def dissertation():
    d=Document()
    d.core_properties.title=title
    d.core_properties.author='Research manuscript'
    margins(d.sections[0],'lowerRoman')
    for sty,sz in [('Normal',12),('Heading 1',18),('Heading 2',14),('Title',22),('Footer',12)]:
        st=d.styles[sty];st.font.name="Times New Roman";st.font.size=Pt(sz)
        st.font.color.rgb=RGBColor.from_string('000000')
        for item in st.element.xpath('./w:pPr/w:pBdr'):item.getparent().remove(item)
        for item in st.element.xpath('./w:rPr/w:rFonts'):
            for a in list(item.attrib):
                if 'theme' in a.lower():del item.attrib[a]
    def par(s,**kwargs):return stylep(d.add_paragraph(s),**kwargs)
    def head(s,new=True):
        p=par(s,sz=18,b=True,center=True,after=16,line=1.1,keep=True)
        p.paragraph_format.page_break_before=new
    def entry(s,bold=False):
        p=d.add_paragraph()
        p.paragraph_format.tab_stops.add_tab_stop(Mm(163),2,1)
        return p
    def caption(s):
        return par(s,b=True,center=True,after=6,before=3,line=1.1,keep=True)
    def addtable(w,vals,key):
        t=d.add_table(rows=0,cols=len(w));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
        for ci,dim in enumerate(w):t.columns[ci].width=Mm(dim)
        for ri,row in enumerate(vals):
            tr=t.add_row()
            prop=tr._tr.get_or_add_trPr()
            addxml(prop,'cantSplit')
            if ri==0:addxml(prop,'tblHeader')
            for j,txt in enumerate(row):
                cell=tr.cells[j];cell.width=Mm(w[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                fill='DCE5EA' if ri==0 else ('EFF3F5' if ri%2==0 else 'FFFFFF')
                addxml(cell._tc.get_or_add_tcPr(),'shd',fill=fill)
                p=cell.paragraphs[0];p.add_run(txt)
                stylep(p,sz=11 if len(w)>=5 else 12,b=ri==0,before=3,after=3,line=1.08,keep=ri<len(vals)-1 or key in notes)
                if j>=(2 if key in ('errors','robust','fresh','contrast','rmse') else 1) and key not in ('literature','cohorts','terms'):p.alignment=A.RIGHT
                borders=addxml(cell._tc.get_or_add_tcPr(),'tcBorders')
                addxml(borders,'bottom',val='single',sz=4,color='C9D4DA')
        if key in notes:
            pp=par(notes[key],sz=11,before=4,after=10,line=1.12)
            for r in pp.runs:r.italic=True
    stylep(d.add_paragraph(title,'Title'),sz=22,b=True,center=True,before=16,after=24,line=1.15)
    par('M.Sc. Data Science and AI',center=True,sz=15,b=True,after=2)
    par('Mithibai College (Autonomous), Mumbai',center=True,after=20)
    par('Dissertation manuscript, 25 December 2026',center=True,after=18)
    head('Abstract',False)
    par(abstract)
    par('Keywords — '+keys+'.')

    head('Contents')
    def pageref(s,k,b=False):
        p=entry(s);p.add_run(s+'\t')
        field(p,'PAGEREF '+k+' \\h')
        stylep(p,b=b,before=4 if b else 0,after=2,line=1.05)
    ch=sec=ft=tt=0;figlist=[];tablist=[];j=0
    for s in body:
        if s.startswith('# '):
            ch+=1;sec=ft=tt=0;j+=1
            pageref(f'{ch}   {s[2:]}','Section'+str(j),True)
        if s.startswith('## '):
            sec+=1;j+=1
            pageref(f'{ch}.{sec}   {s[3:]}','Section'+str(j))
        if s.startswith('@'):
            tt+=1
            tablist.append((f'{ch}.{tt}   {table[s[1:]][0]}','Table'+s[1:]))
        if s.startswith('!'):
            ft+=1
            figlist.append((f'{ch}.{ft}   '+('Pilot weather coverage' if s[1:]=='coverage' else 'Weather error reduction by date and model'),'Figure'+s[1:]))
    pageref('References','RefList',True)
    head('List of Figures')
    for s,k in figlist:pageref(s,k)
    par('List of Tables',sz=18,b=True,center=True,before=19,after=13,line=1.12)
    for s,k in tablist:pageref(s,k)
    par('Abbreviations and notation',sz=18,b=True,center=True,before=20,after=12,line=1.1)
    addtable([44,121],[['Term','Meaning'],['API, UTC','Application programming interface, Coordinated Universal Time'],['CPU, GPU','Central and graphics processing units'],['VADER','Valence Aware Dictionary and sEntiment Reasoner'],['RoBERTa','Robustly optimized BERT pretraining approach'],['BiLSTM','Bidirectional long short-term memory network'],['MAE, RMSE','Mean absolute error and root mean squared error'],['F1','Harmonic mean of precision and recall for a class'],['c, t, r, k','Classifier, target hour, post rank and input budget'],['s, z, y','Mean score, post label and common target'],['b, w, x, T','Intercept, weights, features and earlier training origins'],['d, Δ, N','Paired reduction, its mean and matched hour count']],'terms')
    margins(d.add_section(WD_SECTION_START.NEW_PAGE),'decimal')
    idx=0
    def mark(p,k):
        nonlocal idx
        idx+=1
        tag=addxml(p._p,'bookmarkStart',id=idx,name=k)
        p._p.insert(1,tag)
        addxml(p._p,'bookmarkEnd',id=idx)
    ch=sec=ft=tt=j=0
    for s in body:
        if s.startswith('# '):
            ch+=1;sec=ft=tt=0;j+=1
            p=stylep(d.add_heading(f'{ch}  {s[2:]}',1),sz=18,b=True,center=True,after=16,line=1.1,keep=True)
            if ch>1:p.paragraph_format.page_break_before=True
            mark(p,'Section'+str(j))
        elif s.startswith('## '):
            sec+=1;j+=1
            p=stylep(d.add_heading(f'{ch}.{sec}  {s[3:]}',2),sz=14,b=True,before=6,after=6,line=1.12,keep=True)
            mark(p,'Section'+str(j))
        elif s.startswith('@'):
            tt+=1;key=s[1:];name,w,vals=table[key]
            p=caption(f'Table {ch}.{tt}   {name}');mark(p,'Table'+key)
            addtable(w,vals,key)
        elif s.startswith('!'):
            ft+=1;key=s[1:];file,cap=figs[key]
            p=d.add_paragraph();p.add_run().add_picture(str(out/file),width=Mm(161))
            stylep(p,center=True,after=1,line=1.0,keep=True)
            p=par(f'Figure {ch}.{ft}   {cap}',sz=11,line=1.1,after=12,center=True)
            mark(p,'Figure'+key)
        elif s.startswith('='):
            p=par(eq[s[1:]],sz=12,center=True,line=1.2,after=12)
            for r in p.runs:r.font.name='Cambria Math'
        else:
            s=s.lstrip('+')
            if s.startswith('The archive contains'):s=s.replace('to within 0.000000000001','within a tolerance of 10⁻¹²')
            p=par(s)
            if s.startswith('RQ'):p.paragraph_format.left_indent=Mm(6)
    par('Acknowledgment',b=True,sz=14,keep=True)
    par(ack)
    p=stylep(d.add_heading('References',1),sz=18,b=True,center=True,after=14,line=1.1,keep=True)
    p.paragraph_format.page_break_before=True
    mark(p,'RefList')
    for i,ref in enumerate(refs,1):
        p=par('['+str(i)+']  '+refline(ref),after=12,line=1.5)
        p.paragraph_format.left_indent=Mm(10);p.paragraph_format.first_line_indent=Mm(-10)
        p.paragraph_format.keep_together=True
    d.save(out/'Bluesky-Dissertation.docx')
dissertation()

