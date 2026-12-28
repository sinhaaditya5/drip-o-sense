import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Slider } from '@astryxdesign/core/Slider';
import { Plot, Relay } from '@lucasmarkes/hairline/react';
import params from '../../../design/params.json';

const Hero3D = lazy(() => import('./Hero3D.tsx'));

const REPO = 'https://github.com/sinhaaditya5/drip-o-sense';
const FULL_ML = 500;
const RATE_ML_H = 100;
const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const STEPS = [
  { art: 'weigh', tone: 'sun', title: 'Hang it', text: 'Clip the monitor between the pole and the bag. A load cell feels the weight.', alt: 'The blue monitor with an IV bag hanging below it' },
  { art: 'count', tone: 'mint', title: 'It counts down', text: 'Weight lost is fluid gone. It works out volume, flow rate and time to empty.', alt: 'A smiling drop leaning on a clock' },
  { art: 'warn', tone: 'lilac', title: 'The ward knows', text: `At ${params.alarm.low_ml} mL the buzzer sounds and the nursing station shows the bed.`, alt: 'A nurse waving beside a screen that says Bed 2, 46 mL left' },
];

// What the model shows at the middle of each chapter; scrolling blends between neighbours.
const STORY = [
  { ml: 380, spread: 0, turn: -0.15 },
  { ml: 34, spread: 0, turn: 0.2 },
  { ml: 180, spread: 1, turn: 0.85 },
];
const TONES = ['sky', 'coral', 'navy', 'lilac'];
const PARTS = ['Screen, lights and buzzer', 'ESP32 circuit board', 'Load cell', 'Battery', 'Metal spine', 'Two hooks'];

const UNPROVEN = [
  { icon: 'i_drop', title: 'Accuracy', text: 'Never measured on a real bag.' },
  { icon: 'i_clock', title: 'Hardware', text: 'Runs in an emulator, not yet on the board.' },
  { icon: 'i_bell', title: 'Safety', text: 'Not shown to be safe to hang over a patient.' },
  { icon: 'i_heart', title: 'Benefit', text: 'No clinical testing and no approval.' },
];

const art = (name: string) => `/art/${name}.webp`;

/** Position in the story: 0 is the middle of the first chapter, 1 of the second, and so on. */
function useStoryPosition() {
  const ref = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState(0);
  useEffect(() => {
    let queued = 0;
    const read = () => {
      queued = 0;
      const mid = window.innerHeight * (window.innerWidth > 860 ? 0.55 : 0.78); // below the sticky stage on phones
      const centres = [...(ref.current?.children ?? [])].map((el) => { const r = el.getBoundingClientRect(); return r.top + r.height / 2; });
      let next = 0;
      for (let i = 0; i < centres.length - 1; i++) {
        if (mid > centres[i]) next = i + Math.min(1, (mid - centres[i]) / (centres[i + 1] - centres[i]));
      }
      setPosition(still ? Math.round(next) : next);
    };
    const onScroll = () => { queued ||= requestAnimationFrame(read); };
    read();
    addEventListener('scroll', onScroll, { passive: true });
    addEventListener('resize', onScroll);
    return () => { removeEventListener('scroll', onScroll); removeEventListener('resize', onScroll); cancelAnimationFrame(queued); };
  }, []);
  return [ref, position] as const;
}

function Story() {
  const [ref, position] = useStoryPosition();
  const [hand, setHand] = useState({ ml: 180, spread: 0, turn: 0 });
  const i = Math.min(STORY.length, Math.floor(position));
  // Hold each chapter's pose for a while, then ease to the next.
  const raw = Math.min(1, Math.max(0, (position - i - 0.2) / 0.6));
  const u = raw * raw * (3 - 2 * raw);
  const from = STORY[i] ?? hand;
  const to = STORY[i + 1] ?? hand;
  const mix = (a: number, b: number) => a + (b - a) * u;
  const ml = mix(from.ml, to.ml);
  const spread = mix(from.spread, to.spread);

  const state = ml <= params.alarm.critical_ml ? 'Critically low' : ml <= params.alarm.low_ml ? 'Nearly empty' : 'Monitoring';
  const alarm = state !== 'Monitoring';
  const minutes = Math.round((ml / RATE_ML_H) * 60);

  return (
    <section className="story" data-tone={TONES[Math.round(position)]} aria-label="The monitor in 3D">
      <div className="wrap story-grid">
        <div className="stage3d">
          <Suspense fallback={<p className="loading">Loading the 3D model</p>}>
            <Hero3D ml={ml} fill={ml / FULL_ML} minutes={minutes} alarm={alarm} spread={spread} turn={mix(from.turn, to.turn)} />
          </Suspense>
          <div className="readout" data-alarm={alarm}>
            <strong role="status">{state}</strong>
            <span>{Math.round(ml)} mL, {minutes} min left</span>
            <small>Simulated at {RATE_ML_H} mL/h</small>
          </div>
        </div>
        <div ref={ref}>
          <div className="chapter">
            <h2>Watch it weigh</h2>
            <p>Every drop makes the bag a little lighter. Keep scrolling and the screen counts down.</p>
          </div>
          <div className="chapter">
            <h2>Then it warns</h2>
            <p>Below {params.alarm.low_ml} mL the red light comes on and the buzzer sounds.</p>
          </div>
          <div className="chapter">
            <h2>Look inside</h2>
            <ul className="parts">{PARTS.map((part) => <li key={part}>{part}</li>)}</ul>
          </div>
          <div className="chapter">
            <h2>Your turn</h2>
            <div className="panel">
              <Slider label="Fluid in the bag, mL" width="100%" value={hand.ml} min={0} max={FULL_ML} onChange={(v: number) => setHand({ ...hand, ml: v })} />
              <Slider label="Pull it apart" width="100%" value={hand.spread} min={0} max={1} step={0.01} valueDisplay="none" onChange={(v: number) => setHand({ ...hand, spread: v })} />
              <Slider label="Turn it" width="100%" value={hand.turn} min={-1.6} max={1.6} step={0.05} valueDisplay="none" onChange={(v: number) => setHand({ ...hand, turn: v })} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default function Landing() {
  return (
    <div className="site">
      <div className="band hero" data-tone="teal">
        <header className="wrap nav">
          <a className="logo" href="#top">Drip-Sense</a>
          <nav aria-label="Main">
            <a href="#how">How it works</a>
            <a href="#film">Film</a>
            <a href="#results">Results</a>
          </nav>
          <a className="pill" href="/app/">Open the ward</a>
        </header>
        <div className="wrap hero-grid" id="top">
          <div className="hero-copy">
            <h1>Know before the bag runs dry</h1>
            <p>A clip-on monitor that weighs the IV bag and tells the ward when it is nearly empty.</p>
            <a className="pill" href="/app/">Open the 3D ward</a>
            <p className="caution">Unvalidated prototype. Not a medical device.</p>
          </div>
          <div className="hero-art">
            <img src={art('hero')} width="1400" height="1500" alt="A smiling nurse in coral scrubs beside the blue monitor and a hanging IV bag" />
            <p className="chip" data-tone="sun"><img src={art('i_drop')} alt="" /><span><b>Bed 1</b>258 min left</span></p>
            <p className="chip" data-tone="coral"><img src={art('i_bell')} alt="" /><span><b>Bed 2</b>Nearly empty</span></p>
          </div>
        </div>
      </div>

      <main>
        <section className="band" id="how">
          <div className="wrap">
            <h2>From pole to nurse in three steps</h2>
            <ol className="cards">
              {STEPS.map((step, i) => (
                <li key={step.art} data-tone={step.tone}>
                  <span className="count">{i + 1}</span>
                  <img src={art(step.art)} alt={step.alt} loading="lazy" />
                  <h3>{step.title}</h3>
                  <p>{step.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <Story />

        <section className="band" data-tone="coral">
          <div className="wrap split">
            <img src={art('blocked')} alt="A nurse in blue scrubs pointing at a monitor that reads No flow, with a kink in the tubing" loading="lazy" />
            <div>
              <h2>It notices when nothing drips</h2>
              <p>A kinked line leaves the bag full and the patient without fluid. The weight stops changing, so the monitor can tell.</p>
              <ul className="checks">
                <li>Flagged in about 2 minutes at 100 mL/h, in simulation</li>
                <li>About 6 minutes at a slow 20 mL/h</li>
                <li>It never clamps the line, because stopping a drip can do harm</li>
              </ul>
            </div>
          </div>
        </section>

        <section className="band" data-tone="navy" id="film">
          <div className="wrap">
            <h2>See the whole story</h2>
            <video controls muted playsInline preload="metadata" poster="/media/explainer.jpg" src="/media/explainer.mp4" aria-describedby="film-text" />
            <p id="film-text">
              A 42 second animation: a drip checked by eye, the monitor counting down, the warning, the nursing station, a nurse
              changing the bag, a blocked line, the parts inside and what has not been tested.
            </p>
          </div>
        </section>

        <section className="band" id="results">
          <div className="wrap">
            <h2>What the simulation says</h2>
            <p className="intro">Modelled bags with assumed noise and drift. Nothing has been built or measured yet.</p>
            <div className="bento">
              <div data-tone="blue"><strong>0 of 100</strong><p>nearly empty alarms missed</p></div>
              <div data-tone="sun"><strong>Under 1 mL</strong><p>volume error after 10 minutes</p></div>
              <div className="figure"><Plot intensity={0.7} /><p>Weight becomes flow rate</p></div>
              <div className="figure"><Relay intensity={0.7} /><p>Every bed reports to one screen</p></div>
              <div data-tone="mint"><strong>2.2 %</strong><p>rate error or less, at 50 mL/h and above</p></div>
              <div data-tone="lilac"><strong>240 hours</strong><p>of healthy drips with no false alarm</p></div>
            </div>
            <a className="more" href={`${REPO}/blob/main/docs/RESULTS.md`}>Read every result</a>
          </div>
        </section>

        <section className="band" data-tone="mist">
          <div className="wrap">
            <h2>What we have not proven</h2>
            <ul className="unproven">
              {UNPROVEN.map((item) => (
                <li key={item.title}><img src={art(item.icon)} alt="" loading="lazy" /><h3>{item.title}</h3><p>{item.text}</p></li>
              ))}
            </ul>
          </div>
        </section>

        <section className="band closing" data-tone="sun">
          <div className="wrap split">
            <div>
              <h2>Walk round the ward</h2>
              <p>Ten simulated beds on the nursing station screen, in 3D. Find the one that needs you.</p>
              <a className="pill" data-tone="navy" href="/app/">Open the 3D ward</a>
            </div>
            <img src={art('team')} alt="Two waving nurses with a smiling drop between them" loading="lazy" />
          </div>
        </section>
      </main>

      <footer className="band" data-tone="navy">
        <div className="wrap foot">
          <span className="logo">Drip-Sense</span>
          <p>Unvalidated prototype, not a medical device. Keep checking drips by eye.</p>
          <a href={REPO}>Source on GitHub</a>
        </div>
      </footer>
    </div>
  );
}
