from pathlib import Path
from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
import sys, tempfile
ROOT=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/mnt/data/AI_CASE_FILE_GitHub_Final_Review')
OUT=Path(sys.argv[2]) if len(sys.argv)>2 else Path('/mnt/data/AI_CASE_FILE_Final_Report.docx')
D=Document(); sec=D.sections[0]; sec.page_width=Mm(210); sec.page_height=Mm(297); sec.top_margin=Mm(20); sec.bottom_margin=Mm(18); sec.left_margin=Mm(22); sec.right_margin=Mm(22); sec.header_distance=Mm(10); sec.footer_distance=Mm(9); sec.different_first_page_header_footer=True
NAVY='19374F'; TEAL='176E78'; GRAY='526271'; LIGHT='EAF1F4'; FONT='NanumGothic'
def font(r,size=None,bold=False,color=None):
 r.font.name=FONT; r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT); r.bold=bold
 if size: r.font.size=Pt(size)
 if color: r.font.color.rgb=RGBColor.from_string(color)
for name,size,c in [('Normal',11.5,'202C36'),('Heading 1',22,NAVY),('Heading 2',14,TEAL),('Heading 3',11,NAVY),('Caption',8.5,GRAY)]:
 st=D.styles[name]; st.font.name=FONT; st.font.size=Pt(size); st.font.color.rgb=RGBColor.from_string(c); st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT); st.paragraph_format.space_after=Pt(6); st.paragraph_format.line_spacing=1.35
D.styles['Normal'].paragraph_format.space_after=Pt(7)
for n in ['Heading 1','Heading 2','Heading 3']: D.styles[n].paragraph_format.keep_with_next=True
D.core_properties.title='AI CASE FILE | 연구개발 최종보고서'; D.core_properties.author='이석준'; D.core_properties.subject='LLM 기반 자연어 추리 게임의 설계 및 실험 검증'
def p(t='',size=None,bold=False,color=None,align=None):
 z=D.add_paragraph(); font(z.add_run(t),size,bold,color); 
 if align is not None: z.alignment=align
 return z
def h(t): D.add_heading(t,2)
def src(t): p('근거: '+t,8,False,GRAY)
def pg(n,t):
 D.add_page_break(); p(f'RESEARCH & DEVELOPMENT  /  {n:02d}',9,True,TEAL); D.add_heading(t,1)
def tab(headers,rows,widths=None):
 t=D.add_table(rows=1,cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.autofit=False
 if widths:
  for i,w in enumerate(widths): t.columns[i].width=Mm(w)
 for i,x in enumerate(headers):
  c=t.rows[0].cells[i]; c.text=''; font(c.paragraphs[0].add_run(x),10,True,'FFFFFF'); c._tc.get_or_add_tcPr().append(OxmlElement('w:shd')); c._tc.tcPr[-1].set(qn('w:fill'),NAVY)
  if widths:c.width=Mm(widths[i])
 t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
 for j,row in enumerate(rows):
  cells=t.add_row().cells
  for i,x in enumerate(row):
   c=cells[i]; c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER; c.text=''; q=c.paragraphs[0]; q.paragraph_format.space_after=Pt(5);q.paragraph_format.space_before=Pt(5);q.paragraph_format.line_spacing=1.15; font(q.add_run(str(x)),10.2,False,'202C36'); sh=OxmlElement('w:shd');sh.set(qn('w:fill'),LIGHT if j%2==0 else 'F7F9FA');c._tc.get_or_add_tcPr().append(sh)
   if widths:c.width=Mm(widths[i])
  tr=t.rows[-1]._tr.get_or_add_trPr();tr.append(OxmlElement('w:cantSplit'))
 D.add_paragraph().paragraph_format.space_after=Pt(0)
 return t
def image(name,cap,width=145):
 path=ROOT/'docs/images'/name
 with tempfile.TemporaryDirectory() as td:
  f=Path(td)/'image.jpg'; im=Image.open(path).convert('RGB');im.thumbnail((1200,1000));im.save(f,quality=78,optimize=True)
  q=D.add_paragraph(); q.alignment=WD_ALIGN_PARAGRAPH.CENTER; q.paragraph_format.space_after=Pt(2);q.add_run().add_picture(str(f),width=Mm(width));
 q=D.add_paragraph(cap,'Caption');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
header=sec.header.paragraphs[0];font(header.add_run('AI CASE FILE  /  연구개발 최종보고서'),9,True,TEAL);header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT;font(footer.add_run('2026.12.11  |  비공개 검토용  ·  '),8,False,GRAY); field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
# 1 cover
p('RESEARCH & DEVELOPMENT FINAL REPORT',11,True,TEAL).paragraph_format.space_before=Pt(70)
p('AI CASE FILE',40,True,NAVY);p('LLM 기반 자연어 추리 게임의\n설계·파인튜닝·검색 및 통합 검증',25,True,NAVY);p('Design and Experimental Validation of an LLM-Powered Detective Game',12,False,GRAY)
p('연구개발 최종보고서',16,True,TEAL).paragraph_format.space_before=Pt(35)
p('순천향대학교 AI빅데이터학과\nLLM 기말 프로젝트\n이석준 (REDACTED)',12)
p('최종 리비전  V4-R4-Final-Recovery-V1\n연구 기록 기준일  2026.12.09\n보고서 작성일  2026.12.11',10.5,False,GRAY).paragraph_format.space_before=Pt(25)
p('비공개 검토용 · 공개 권리 및 전체 재현성 검증 전',9,True,TEAL).paragraph_format.space_before=Pt(26)
# 2
pg(1,'요약 및 핵심 성과')
p('국문 초록',12,True,TEAL)
p('본 연구는 선택형 대화 중심 추리 게임의 질문 제약을 완화하기 위해 자연어 심문, 증거 기반 검색, 캐릭터 페르소나, 이미지 관찰 및 수사 보고서 분석을 결합한 AI CASE FILE을 설계·구현하였다. 사건의 진실과 증거 공개, 객관적 판정은 Python 규칙으로 관리하며, 생성형 모델은 제한된 지식 범위에서 대화와 보조 피드백을 담당하도록 분리하였다. Qwen3-8B에 QLoRA를 적용해 V1(96개), V2(159개), V3(1,000개)를 학습했고, 질문 라우팅 및 어댑터 혼합, 대화 메모리 개선을 통해 후속 시스템을 구축하였다. 신규 검색 질문 20개에서 Adaptive RAG의 Recall@3는 84.375%, MRR@3는 82.29%였으며, 최종 복구 리비전에서 통합 자동 검사 31/31 및 Judge 검사 23/23을 기록하였다. 단, 독립적인 의미 품질 평가와 전체 재현 실행은 완료하지 않았으므로 결과를 일반적인 게임 정확도나 모델 성능으로 확대 해석하지 않는다.')
p('핵심어  |  대규모 언어 모델, QLoRA, Adaptive RAG, Persona, VLM, AI Judge',9,True,GRAY)
tab(['핵심 결과','관측값','해석 범위'],[['실제 추가 학습','3회 / 최대 1,000개','각기 다른 학습 구성'],['신규 검색 평가','Recall@3 84.375%','20문항 중 관련 16개'],['최종 통합 및 Judge','31/31 · 23/23','자동 검사, 의미 평가 아님']],[42,50,74])
h('보고서 구성')
tab(['장','내용','쪽'],[['1–3','요약 · 연구 배경 및 개발 이력 · 시스템 구조','2–4'],['4–6','데이터 · 학습 및 효과 · 페르소나 실험','5–7'],['7–9','검색 성능 · 후속 검증 · 서비스 시연','8–12'],['10–11','재현성·배포 · 결론과 근거 목록','13–14']],[25,120,21])
# 3
pg(2,'연구 배경 및 수행 범위')
h('2.1 문제 정의 및 연구 목표')
p('기존 선택형 게임에서는 플레이어가 정해진 대사나 진술을 선택한다. 본 프로젝트는 사용자가 직접 질문을 구성하고, 이전 진술 및 증거를 이용하여 후속 질문을 할 수 있도록 설계했다. 핵심 문제는 자유로운 생성이 사건 설정의 변경, 근거 없는 자백, 증거 누출로 이어지지 않도록 제한하는 것이다.')
tab(['연구 질문','평가 접근'],[['RQ1. 추가 학습이 답변을 개선하는가?','동결된 질문 기반 학습 전후 지표와 사람 페르소나 검토'],['RQ2. 검색 방식을 어떻게 개선할 수 있는가?','동일 질문군에서 Sparse / Dense / Hybrid / Adaptive 비교'],['RQ3. 자유 심문과 사건 일관성을 함께 유지할 수 있는가?','라우팅·메모리·Guard·VLM·Judge의 통합 및 실패 검사']],[72,94])
h('2.2 개발 경과')
tab(['시점','주요 수행 내용'],[['11/23–25','규칙 기반 MVP → Qwen3-8B 로컬 추론·RAG·세션 저장'],['11/30','발표 및 교수 상담: 구현뿐 아니라 실험과 효과 제시 요구'],['11월 말–12/2','V1·V2 학습, Hybrid Persona, Adaptive RAG, Ultimate 통합'],['12/8','발표 일정(7분). 제공 PPT의 당시 V3-R2 실험과 한계 정리'],['12/9','V3 fast, 어댑터 혼합, 메모리·Compact Actor·최종 복구 및 검증'],['12/11','기말 제출용 보고서와 비공개 GitHub 연구 기록 정리']],[34,132])
p('개발 시점은 확보한 로그와 발표 기록을 연결한 것이다. 대화방별 정확한 시작·종료일 및 실제 발표에서 설명한 범위는 확정하지 않았다.',9,False,GRAY)
src('발표 PPT 3–5, 17–28; docs/DEVELOPMENT_HISTORY.md, docs/PRESENTATION.md.')
# 4
pg(3,'시스템 설계 및 구현 방법')
h('3.1 전체 처리 흐름')
tab(['계층','주요 처리 및 기술'],[['사용자 / Web UI','현장 조사, 증거 선택, 자연어 질문, 보고서 제출 (HTML/CSS/JavaScript)'],['API / 사건 상태','FastAPI, 세션별 발견 증거와 대화 이력, 결정론적 게임 엔진'],['검색·대화','허용된 Fact Registry → Adaptive RAG → Qwen3-8B + Persona 어댑터 → 검증/대체 응답'],['시각 분석','Qwen3-VL-2B-Instruct, 장면 및 증거 영역 관찰, OCR'],['판정·피드백','Python 규칙 판정과 별도 AI Judge 분석']],[43,123])
h('3.2 정보 보호와 역할 분리')
p('질문마다 세션의 발견 증거 및 용의자가 알 수 있는 지식 범위를 확인한다. 발표 시점의 Fact Registry는 13개 공개 사실을 관리하며, 관련 근거 최대 3개를 답변 입력에 전달한다. 발견하지 않은 증거 및 사건 정답은 검색 대상에서 제외하도록 설계했다. Grounding 및 응답 검증이 실패할 경우 생성 결과를 그대로 제공하지 않고 대체 응답을 사용한다.')
p('VLM의 관찰 결과는 검증된 증거가 아니며, 그 자체로 증거 공개나 사건 정답 판정을 수행하지 않는다. 수사 보고서 제출에서 Python은 정답과 객관 항목을 판정하고, AI Judge는 서술형 추론의 강점 및 보완점을 분석한다. 모델이 게임 판정을 임의로 변경하는 구조와 구별된다.')
h('3.3 발표 모델과 최종 모델의 구분')
p('발표 자료의 V3-R2는 질문 의도에 따라 V2+RAG 또는 V3 Persona를 선택하는 구조이다. 12월 9일 최종 복구 리비전은 V2/V3 어댑터 0.7/0.3 혼합과 Compact Actor, 메모리 및 VLM 복구 경로를 적용했다. 두 구조를 동일 버전으로 기술하지 않는다.')
src('발표 PPT 10–16; docs/ARCHITECTURE.md; final_runtime_recovery_manifest.json.')
# 5
pg(4,'데이터 구축과 품질 관리')
h('4.1 C.R.I.M.E. Corpus 기반 특성 분석')
p('발표 기록에 따르면 Harvard Dataverse의 영어 법과학 대화 자료(forensic_transcript_df.csv, 약 2.42GB)에서 부인, 반문, 망설임 등 13가지 대화 특징을 분석했다. 화자 역할 및 학습 이용권한이 확인되지 않아 원문을 직접 번역하거나 학습하지 않았다. V2 한국어 합성 데이터 중 33/159개(20.8%)에 분석 특징을 참고하였다.')
h('4.2 한국어 실제 대화 데이터')
p('AI Hub 044. 페르소나 대화(ID 71302)의 발표 기록상 규모는 28,768개 대화 및 519,072개 발화이다. 직업, 학교, 경제, 시사, IT 등을 중심으로 화자·페르소나 속성을 추출하고 SFT 형식으로 변환했다. 원본 대화 ID 및 정확 일치 텍스트의 중복 검사에서 중복 0건으로 기록되었다. 의미 중복까지 제거했다는 근거는 없다.')
tab(['데이터','학습','검증','용도/제약'],[['V1 Persona','96','별도 평가','초기 추가 학습'],['V2 합성','159','27','인물별 학습 53 / 검증 9'],['V3 실제 한국어','1,000','200','검증 정량 결과 미확보'],['STEP 105 후보','1,090','109','미검증으로 본학습 보류']],[46,25,25,70])
h('4.3 학습 목표 및 분리 원칙')
p('SFT는 질문과 목표 답변을 함께 입력하되 Assistant 응답 토큰에 대해서만 손실을 계산하도록 구성했다. 동일 사실의 내용과 캐릭터 표현을 구분해 학습 데이터에 반영했다. 원본 학습 기록에는 검증·시험 데이터의 학습 사용 여부가 false로 표시되지만, 전체 의미 유사도 검사 및 독립적인 라벨 품질 검증은 수행 완료로 판단하지 않았다.')
p('권리 관리: 원본 코퍼스 및 AI Hub 가공 자료는 공개 이용권한 확인 전 GitHub에 등록하지 않는다. 본 보고서는 집계 수치만 인용하며 학습 원문을 수록하지 않는다.',9,False,GRAY)
src('발표 PPT 6–9, 36; RESEARCH_EVIDENCE 02·03의 데이터 manifest 및 training_result.json.')
# 6
pg(5,'QLoRA 학습 설계 및 결과')
h('5.1 학습 설정')
p('Qwen3-8B 기반 모델을 고정하고 NF4 4-bit 양자화와 LoRA를 사용하였다. 공통 설정은 rank 8, alpha 16, dropout 0.05, 학습률 1e-4, batch 1, gradient accumulation 4, seed 42, double quantization이다. 학습 파라미터는 21,823,488개이며 발표 기록상 전체의 약 0.2657%이다. V2와 V3는 동일 Base에서 별도 어댑터를 초기화했다.')
tab(['버전','예제 / steps','Epoch / 길이','Training loss'],[['V1','96 / 48','2 / 512','1.14154'],['V2 R1','159 / 80','2 / 640','1.31383'],['V3 fast','1,000 / 250','1 / 384','2.03634']],[34,45,47,40])
image('05_training_loss.png','그림 1. V2-R1 실제 학습 Loss (발표 PPT 12쪽 그림 추출)',104)
p('V2는 발표 기록상 약 246초, 마지막 Step Loss 1.106이었다. Training loss는 훈련 목적함수의 관측값이며 데이터·길이·epoch가 서로 달라 버전 간 직접 순위를 정할 수 없다. 검증 손실과 독립 품질 평가는 별도로 필요하다.',9.5)
src('RESEARCH_EVIDENCE 01–03 training_result.json; 발표 PPT 12–13, 39.')
# 7
pg(6,'학습 효과와 페르소나 실험')
h('6.1 V1 학습 전후 동일 평가')
p('발표 자료의 별도 질문 24개를 이용해 Base와 V1을 비교하였다. NLL과 perplexity는 목표 응답에 대한 모델의 예측 적합도를, ROUGE-L은 참조 답변과의 문자열 수준 유사도를 나타낸다.')
tab(['지표','Base','V1','변화'],[['Assistant NLL','3.17099','0.65851','−79.23%'],['Perplexity','23.8311','1.93191','−91.89%'],['ROUGE-L F1','0.10387','0.26424','+0.16037'],['평균 생성 시간(s)','1.44419','0.94247','−34.74%'],['평균 생성 토큰','69.125','22.1667','−67.93%']],[62,33,33,38])
p('짧은 응답으로 바뀌면서 생성 시간도 줄었다. 그러나 실제 답변의 사실성·추리력 개선을 증명하지는 않는다. 읽기 작업량과 실제 반출량을 구분하지 못한 학습 후 오류가 발표 자료에 남아 있다.')
h('6.2 V2 페르소나 식별 평가')
p('3모델 × 45개 동결 질문으로 135회 추론을 수행했다. 사람 검토는 전체 중 45개(각 모델 15개)이며 독립 블라인드 평가가 아니다.')
tab(['모델','정답','오답','미판정'],[['Base','5','3','7'],['V1','4','3','8'],['V2','6','3','6'],['합계','15','9','21']],[54,37,37,38])
p('전체 식별 정확도 15/45(33.33%), 판정된 응답만의 정확도 15/24(62.5%)이다. 후자는 미판정 응답을 제외한 값이라 전체 정확도로 사용할 수 없다. 학습만으로 성격을 충분히 분리하기 어렵다는 결과를 바탕으로 한국어 데이터 및 라우팅을 개선하였다.')
src('final_training_comparison.json; review_summary.json; 발표 PPT 18–19, 35.')
# 8
pg(7,'Adaptive RAG 비교 실험')
h('7.1 실험 설계')
p('문자 n-gram 기반 Sparse, Qwen3-Embedding-0.6B 기반 Dense, RRF Hybrid, 조건부 Adaptive를 동일 질문에서 비교했다. 기존 24문항과 신규 20문항은 별도 평가군이다. 신규 질문은 관련 16개·무관 4개이며 Dense threshold 0.35, RRF k=10, Adaptive fallback 8회로 기록되어 있다.')
tab(['검색 방식','기존 Recall@3','신규 Recall@3','신규 MRR@3','평균 시간(s)'],[['Sparse','100.00%','62.50%','61.46%','0.00108'],['Dense','75.00%','68.75%','60.42%','0.25569'],['Hybrid','100.00%','81.25%','72.92%','0.25678'],['Adaptive','미측정','84.375%','82.29%','0.05765']],[31,33,35,33,34])
h('7.2 결과 해석')
# Native table with proportional bars, one row per result; labels and values are aligned.
for label,score in [('Sparse',62.5),('Dense',68.75),('Hybrid',81.25),('Adaptive',84.375)]:
 q=D.add_paragraph();q.paragraph_format.space_after=Pt(5);font(q.add_run(f'{label:<9} '),10.5,True,NAVY);font(q.add_run('■'*round(score/4)),10.5,False,TEAL if label=='Adaptive' else '7697AB');font(q.add_run(f'  {score:.2f}%'),10.5,True,NAVY)
p('그림 2. 신규 질문군 Recall@3 (검색 로그의 수치로 재구성)',8.5,False,GRAY)
p('Adaptive는 Sparse 대비 Recall@3가 21.875%p 높고 Hybrid 대비 3.125%p 높았다. Hybrid 대비 평균 구성요소 시간은 약 77.5% 감소하였다. 네 방법 모두 해당 무관 질문 거부 4/4 및 증거 누출 0을 기록했다. 단, 전체 생성 시간 및 정답률과는 별개이며 한 사건의 제한된 질문군에 대한 결과이다.')
src('05_RAG/evaluation_result.json, 기존 benchmark 기록; 발표 PPT 23.')
# 9
pg(8,'라우팅·메모리·어댑터 개선')
h('8.1 질문 분류 및 실패 분석')
p('초기 V3는 일상·감정 질문의 일부 표현을 인식하지 못해 V2 경로로 전달했다. R2는 한국어 질문 표현을 확장하고 보호 경로를 우선하도록 수정하였다. 용의자 3명 × 질문 10개 × 3버전의 90개 응답 비교에서 V3 경로 사용은 1/30에서 25/30으로, 반복 답변은 12회에서 0회로 변했다. 라우팅 단위 검사 16/16을 통과했지만 학습 단독 효과가 아니다. 발표 당시 R3는 허위 자백, 직업 오류 및 기억 혼동 차단 단위 검사 16/16을 통과한 미배포 단계였다.')
h('8.2 12월 9일 후속 실험')
tab(['단계','관측 결과','남은 문제'],[['V3-R3 Memory','유효 30/30 · 기억 9/9 · 격리 2/2','제한된 질문'],['V4 Unified','생성 49/66 · 중복 15 · 기억 3/9','기억 및 중복'],['V4-R3 비교','생성 38/66 · 중복 8 · 기억 9/9','생성 비중 감소'],['V4-R4 Compact Actor','생성 23/24 · 중복 0 · 기억 9/9','보호 12/12, 의미 검토 미완료']],[43,83,40])
p('V2/V3 어댑터 혼합 6조건 × 12응답 비교에서 V2 only 12/12, V3 only 11/12, 0.7/0.3 11/12, 0.5/0.5 10/12, 0.3/0.7 11/12, 1.0/1.0 12/12의 자동 Guard 결과가 기록되었다. 최종 0.7/0.3 조합은 독립적인 사람 평가에서 최적이라고 입증한 것이 아니다. Compact Actor 별도 18응답 시험에서는 질문 반복, 시간 누락, 불확실성 누락으로 3건이 거절되었다.')
p('의사결정: 학습량 확대만으로 해결하지 않고 질문 의도, 지식 경계, 메모리 및 응답 검증을 함께 조정하였다. 최종 복구는 추가 학습 없이 런타임을 개선한 단계로 기록되었다.')
src('발표 PPT 20–22, 40–41; 04_MULTILORA_PERSONA/evaluation_summary.json 및 blend_evaluation_summary.json.')
# 10
pg(9,'최종 통합 및 서비스 검증')
h('9.1 단계별 검증')
tab(['검증','보존 결과','검증 범위'],[['Ultimate (12/2–3)','39/39 처리 · 평균 0.788초','용의자 36, 한별 3; 응답 정확도 아님'],['기존 사건 판정','객관 70/70','실제 플레이 1회; 자연어 논리 30점 미평가'],['최종 복구 기능','24/24; 유효 50/50','기존 identity 시험 1개 대체'],['배포 검사','14/14','별도 VLM/Judge 실행 검증 전 단계'],['최종 통합','31/31; 증거 VLM 5/5','장면 실제 추론, 의미 검토 미완료'],['보고서 및 Judge','23/23; HTTP 200 / 중복 409','solved=true, Judge 의미 검토 미완료']],[42,57,67])
h('9.2 VLM 및 수사 보조')
p('최종 복구 통합 기록에는 장면 실제 VLM 추론 9.541초, 증거 이미지 5/5 실제 VLM, 시각 메모리 6개가 기록되었다. 용의자 응답 6개 중 통합 생성 5개, 한별 7개 중 생성 5개·규칙 1개·fallback 1개였다. 한별이 시간을 지어내거나 잘못 귀속한 사례는 대체 처리되었다. 이러한 예외는 품질 개선 과제로 남는다.')
h('9.3 수사 보고서 및 Judge')
p('보고서 제출 요청은 HTTP 200, 중복 제출은 HTTP 409로 기록되었으며 실제 보고서 처리 시간은 7.279초였다. 기존 코드의 report API 및 Judge 구현과 최종 복구 로그를 구분한다. 검사 결과는 API 상태 및 규칙 판정 등을 확인한 것으로, 평가문 생성의 사실성과 교육적 유용성은 별도 검토가 필요하다.')
p('최종 상태: 단위·기능·배포·통합 검사의 서로 다른 분모를 합산하지 않는다. 원본 manifest 및 통합 기록의 full_integration_verified는 false로 표시되어 있어 전체 검증 완료를 주장하지 않는다.',9.5,True,TEAL)
src('07_FINAL_INTEGRATION/integration_summary.json; 08_JUDGE_PRIVATE_SPOILERS/judge_test_summary.json; final_runtime_recovery_manifest.json; deployment_result.json.')
# 11
pg(9,'서비스 구현 증빙 — 실제 화면')
h('9.4 현장 조사')
p('아래 그림은 Ultimate 발표 자료에서 추출한 실제 UI이다. 12월 9일 최종 복구 리비전을 새로 실행해 촬영한 화면은 아니다. 사건 정답과 주요 증거 상세 노출을 피하여 일부 화면을 크롭하였다.')
image('01_game_intro.png','그림 3. 게임 진입 및 사건 소개 (발표 PPT 4쪽)',150)
image('02_scene.png','그림 4. 현장 조사 UI (발표 PPT 4쪽)',150)
p('플레이어는 사건 정보를 확인한 뒤 현장을 탐색하고 증거를 발견한다. 발견한 증거와 연결된 사실을 대화에 사용할 수 있도록 상태를 관리한다.',9.5)
src('docs/IMAGE_PROVENANCE.md. 이미지 공개 권한 미확인, 비공개 검토용.')
# 12? currently page 11? cover 1+ pages 1-9 + duplicate 9 = 11. next p12.
pg(9,'서비스 구현 증빙 — 대화 및 보조')
h('9.5 자연어 심문 및 수사 지원')
image('03_interrogation.png','그림 5. 실제 용의자 심문 UI (발표 PPT 32쪽)',150)
image('04_investigation_partner.png','그림 6. AI 수사 파트너 UI (발표 PPT 32쪽)',150)
p('사용자는 자연어로 용의자에게 질문하고, AI 수사 파트너 한별에게 수사 진행 및 가설 검토를 요청할 수 있다. 초기 시스템의 실제 복합 질문에는 재질문 요청 및 대체 응답이 존재했다. 이 화면을 근거로 모든 심문이 정확하다고 판단하지 않는다.',9.5)
src('발표 PPT 32–33; docs/IMAGE_PROVENANCE.md.')
# 13
pg(10,'개발 환경·재현성·제출 관리')
h('10.1 시스템 구성 및 보존')
tab(['분류','기술 및 자료'],[['개발 환경','학교 GPU 서버 RTX 4070 12GB(발표 기록), Python/FastAPI, 웹 UI'],['학습·추론','Transformers, PEFT, bitsandbytes 기반 QLoRA; Qwen3-8B 로컬 추론'],['검색 및 이미지','Qwen3-Embedding-0.6B, Qwen3-VL-2B-Instruct'],['백업','5개 ZIP, 10,284,016 bytes, SHA256/CRC 검증 기록'],['정적 코드 검사','원본 Python 231개 AST parse 오류 0; 실행 테스트와 구별'],['GitHub','jun5007/AI-CASE-FILE, 비공개; 기존 112파일 원격 확인']],[42,124])
h('10.2 재현 절차와 제한')
p('재현 시에는 의존성 설치, 권리 확인된 동일 Base 및 어댑터 준비, 사건 리소스와 임베딩·VLM 설정 복원, 단위 검사, 실제 API 시나리오, 동결 질문 평가 순으로 검증한다. 보존된 requirements 파일은 기존 코드 참고용이며 최종 복구 런타임 전체가 GitHub에 등록된 것은 아니다. 본 작업에서는 모델 실행·재학습·전체 설치 검증을 수행하지 않았다.')
h('10.3 정보 보호 및 전달물')
p('원본 백업 분류는 PRIVATE_RESEARCH_BACKUP이며 공개 승인은 false이다. 학교 서버 경로가 포함된 코드가 탐지되었고 모델 가중치 및 원본 데이터는 제외되었다. 사건 정답·원본 응답·서버 인증정보·학습 원문은 본 보고서에 포함하지 않는다. 이미지 역시 공개 권한 확인 전 비공개 검토용으로만 사용한다.')
p('저장소: https://github.com/jun5007/AI-CASE-FILE\n주요 근거: README.md, docs/EXPERIMENTS.md, docs/ARCHITECTURE.md, docs/metrics.csv, docs/RELEASE_REVIEW.md. GitHub의 최신 보고서 등록 상태는 별도 원격 확인을 기준으로 한다.',9)
src('final_backup_verification.json; 원본 백업 및 이전 원격 검증 결과.')
# 14
pg(11,'결론 및 후속 연구')
h('11.1 연구 성과')
p('본 프로젝트는 자연어 추리 게임을 실제 서비스로 구현하고, 캐릭터 대화의 품질과 사건 일관성을 위해 QLoRA, RAG, 메모리, VLM 및 독립 Judge를 결합하였다. 특히 신규 검색군에서 Adaptive의 회수율 및 MRR 증가, 질문 라우팅 개선, 통합 검사 통과는 설계 개선의 구체적 근거다. 학습 전후 지표 개선과 사람 페르소나 판별 결과의 간극을 확인함으로써 추가 학습만으로 품질이 해결되지 않는다는 점도 드러났다.')
h('11.2 연구 한계 및 향후 계획')
tab(['우선','검증 과제','판정 기준 제안'],[['1','독립 품질 평가','신규 동결 질문, 사람 복수 평가자, 미판정 별도 집계'],['2','동일 조건 모델 비교','동일 질문·생성 조건에서 Base/V1/V2/V3 및 혼합 비교'],['3','재현 및 장기 대화','별도 환경 설치, 실제 GPU/지연, 세션 격리와 누출 검사'],['4','자산 권리 및 확장','공개 가능한 샘플 사건, 데이터 및 이미지 권리 확인']],[20,52,94])
p('교수님 상담에서 강조한 “어떤 실험을 해서 무슨 효과가 났는지”를 보고서의 중심으로 삼았다. 향후 목표는 기능 추가보다 독립 평가의 신뢰성 및 재현성 확보이다. 이 문서는 관측된 연구 성과와 미완료 과제를 함께 제출하는 연구개발 최종보고서이다.')
h('11.3 주요 근거 자료 및 데이터 출처')
p('[1] AI CASE FILE 원본 발표 PPT (41장), 수정본 (45장), 2026년 12월.\n[2] AI_CASE_FILE3_RESEARCH_EVIDENCE.zip: 01–08 학습·검색·통합 로그.\n[3] AI_CASE_FILE3_SOURCE_SNAPSHOT.zip 및 final_backup_verification.json.\n[4] Harvard Dataverse, C.R.I.M.E. Corpus (발표 PPT 6쪽).\n[5] AI Hub, 044. 페르소나 대화, 데이터셋 ID 71302 (발표 PPT 8–9쪽).\n[6] 2026-11-30 상담 피드백 정리 및 docs/PRESENTATION.md.\n[7] GitHub, jun5007/AI-CASE-FILE, docs/ 및 source/.',9)
p('출처 [4]·[5]는 발표 및 프로젝트 기록에 근거한 데이터 식별 정보이며 외부 원문 라이선스를 별도로 확인하지 않았다. 논문 게재·기업 납품 또는 교수님의 성과 인증을 주장하는 문서는 아니다.',8.5,False,GRAY)
OUT.parent.mkdir(parents=True,exist_ok=True);D.save(OUT)
