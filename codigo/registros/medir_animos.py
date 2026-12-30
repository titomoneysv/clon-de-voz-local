"""Mide en las grabaciones de Tito cada animo contra 'explicando': tono, rango, velocidad, final de frase, brillo e identidad (vector de hablante del modelo)."""
import json,os,sys,re,numpy as np,soundfile as sf
sys.path.insert(0,'.');import voz,parselmouth,mlx.core as mx
from mlx_audio.tts.utils import load_model
def silabas(t): return len(re.findall(r'[aeiouáéíóúü]+',t.lower()))
def rasgos(x,sr):
    p=parselmouth.Sound(x.astype(np.float64),sr).to_pitch_ac(time_step=.01,pitch_floor=65,pitch_ceiling=340,voicing_threshold=.5).selected_array['frequency'];v=p[p>0];st=12*np.log2(v/100)
    n=480;e=20*np.log10(np.sqrt((x[:len(x)//n*n].reshape(-1,n)**2).mean(1))+1e-6);act=e>e.max()-35
    S=np.abs(np.fft.rfft(x*np.hanning(len(x))))**2;f=np.fft.rfftfreq(len(x),1/sr);b=lambda a,c:S[(f>=a)&(f<c)].sum()
    return dict(hz=float(np.median(v)),rango=float(np.percentile(st,95)-np.percentile(st,5)),din=float(e[act].std()),hab=float(act.sum()*.02),brillo=float(10*np.log10(b(2000,8000)/b(100,1000))))
if __name__=='__main__':
    d=json.load(open('emociones.json'));m=load_model(os.path.join(voz.M,voz.RUTAS['qwen']));V={};R={}
    for k in d:
        x,sr=sf.read(f'referencia/emociones/{k}.wav',dtype='float32');x=x if x.ndim==1 else x.mean(1)
        if sr!=24000: voz.ff('-i',f'referencia/emociones/{k}.wav','-ar','24000','-ac','1','/tmp/_e.wav');x,sr=sf.read('/tmp/_e.wav',dtype='float32')
        q=rasgos(x,sr);q['sil']=silabas(d[k]['texto'])/q['hab'];R[k]=q;v=np.array(m.extract_speaker_embedding(mx.array(x)).astype(mx.float32)).reshape(-1);V[k]=v/np.linalg.norm(v)
    a=R['explicando'];print('animo        Hz  tono_st rango  sil/s din brillo ident')
    for k,q in sorted(R.items(),key=lambda z:-float(V[z[0]]@V['explicando'])):print(f"{k:11}{q['hz']:5.0f}{12*np.log2(q['hz']/a['hz']):8.1f}{q['rango']:6.1f}{q['sil']:6.1f}{q['din']:5.1f}{q['brillo']:6.1f}{float(V[k]@V['explicando']):7.3f}")
    json.dump(R,open('registros/animos_medidos.json','w'),indent=1)
