import PaperChart, { PaperTable } from '../components/PaperChart.jsx'
import { PAPER_ROWS } from '../data/paperTable1.js'
import { useI18n } from '../i18n.js'

const scope = PAPER_ROWS.find((r) => r.id === 'scope')
const pranet = PAPER_ROWS.find((r) => r.id === 'pranet')
const gain = (i) => (scope.dice[i] - pranet.dice[i]).toFixed(2)
const seenGain = ((scope.dice[0] + scope.dice[1] - pranet.dice[0] - pranet.dice[1]) / 2).toFixed(2)
const unseenGain = ((scope.dice[2] + scope.dice[3] + scope.dice[4] - pranet.dice[2] - pranet.dice[3] - pranet.dice[4]) / 3).toFixed(2)

function Fact({ label, value, sub }) {
  return (
    <div className="card">
      <div className="label">{label}</div>
      <div className="stat mt-3">{value}</div>
      <div className="mt-1.5 text-[12px] text-ink-soft">{sub}</div>
    </div>
  )
}

export default function PaperScreen() {
  const { t } = useI18n()
  return (
    <>
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Fact label={t('paper.factMean')} value={`${scope.mean.toFixed(2)}%`} sub={t('paper.factMeanSub')} />
        <Fact label={t('paper.factGain')} value={`+${(scope.mean - pranet.mean).toFixed(2)}`} sub={t('paper.factGainSub', { from: pranet.mean.toFixed(2), to: scope.mean.toFixed(2) })} />
        <Fact label={t('paper.factSeen')} value={`+${seenGain}`} sub={t('paper.factSeenSub')} />
        <Fact label={t('paper.factUnseen')} value={`+${unseenGain}`} sub={`ETIS +${gain(4)}, ColonDB +${gain(3)}, CVC-300 +${gain(2)}`} />
      </div>
      <section className="card">
        <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="card-title">{t('paper.chartTitle')}</h2>
          <span className="text-[12px] text-ink-mute">{t('paper.chartAxis')}</span>
        </div>
        <p className="mb-4 text-[12px] text-ink-soft">{t('paper.chartHint')}</p>
        <PaperChart height={330} width={1100} />
      </section>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <section className="card lg:col-span-8">
          <h2 className="card-title mb-3">{t('paper.table')}</h2>
          <PaperTable />
        </section>
        <section className="card lg:col-span-4">
          <h2 className="card-title mb-3">{t('paper.protocol')}</h2>
          <ul className="list-disc space-y-2 pl-5 text-[13px] leading-relaxed text-ink-soft">
            {t('paper.protocolNotes').map((n) => <li key={n}>{n}</li>)}
          </ul>
        </section>
      </div>
    </>
  )
}
