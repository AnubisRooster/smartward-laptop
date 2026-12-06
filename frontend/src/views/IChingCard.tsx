import { useState } from 'react';
import { errText, post } from '../api';
import { useLoad, useNav } from '../hooks';
import { Btn, Card, Err, Spin, inputCls } from '../ui';

const Line = ({ t }: { t: number }) => {
  const solid = t === 7 || t === 9, changing = t === 6 || t === 9;
  return <div className="flex items-center gap-2" aria-label={`${solid ? 'solid' : 'broken'} line${changing ? ', changing' : ''}`}>
    <div className="flex h-2 w-24 justify-between">{solid ? <div className="w-full rounded-sm bg-zinc-200" /> : <><div className="w-[44%] rounded-sm bg-zinc-200" /><div className="w-[44%] rounded-sm bg-zinc-200" /></>}</div>
    <span className="w-3 text-xs text-amber-300">{changing ? '○' : ''}</span></div>;
};

export function HexagramFigure({ cast }: { cast: any }) {
  return <div className="flex flex-wrap items-start gap-x-6 gap-y-3">
    <div className="space-y-1.5" role="img" aria-label={`Hexagram ${cast.primary.n}, ${cast.primary.name}`}>{[...cast.lines].reverse().map((t: number, i: number) => <Line key={i} t={t} />)}</div>
    <div className="min-w-0 flex-1 basis-56">
      <div className="text-lg">{cast.primary.n}. {cast.primary.name} <span className="text-sm text-zinc-500">{cast.primary.pinyin}</span></div>
      <p className="text-sm text-zinc-400">{cast.primary.theme}.</p>
      {cast.relating && <p className="mt-1 text-sm text-zinc-300">Becoming {cast.relating.n}. {cast.relating.name}: {cast.relating.theme}. <span className="text-zinc-500">Changing lines: {cast.changing.join(', ')}.</span></p>}
    </div></div>;
}

export default function IChingCard() {
  const { data, setData } = useLoad<any>('/iching/today'); const { go } = useNav();
  const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const cast = data?.cast;
  const run = async (fn: () => Promise<void>) => { setBusy(true); setErr(''); try { await fn(); } catch (e) { setErr(errText(e)); } finally { setBusy(false); } };
  const doCast = () => run(async () => setData(await post('/iching/cast', { question: q })));
  const talk = () => run(async () => { const r = await post(`/iching/${cast.id}/chat`, {}); go('chat', { convId: r.id }); });
  const ask = () => run(async () => { const r = await post('/conversations', { mode: 'iching' }); go('chat', { convId: r.id }); });
  if (!data) return null;
  return <Card className="mb-3">
    <div className="mb-1 flex items-center gap-2"><h2 className="font-medium">I Ching: today’s cast</h2><Btn small onClick={ask} disabled={busy} title="Ask a question in chat: the app throws the coins for it">Ask in chat</Btn></div>
    {!cast ? <>
      <p className="mb-2 text-sm text-zinc-400">Three coins, six tosses: one hexagram a day. Hold a question in mind, or leave it blank.</p>
      <div className="flex gap-2"><input className={inputCls} placeholder="Your question (optional)" value={q} maxLength={300} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && doCast()} />
        <Btn kind="primary" onClick={doCast} disabled={busy}>{busy ? <Spin /> : 'Cast'}</Btn></div></> : <>
      <HexagramFigure cast={cast} />
      {cast.question && <p className="mt-1 text-xs text-zinc-500">Question: {cast.question}</p>}
      <div className="mt-2"><Btn small kind="primary" onClick={talk} disabled={busy}>{busy ? <Spin /> : cast.conv_id ? 'Continue the reading' : 'Read it with me'}</Btn></div></>}
    <Err>{err}</Err>
  </Card>;
}
