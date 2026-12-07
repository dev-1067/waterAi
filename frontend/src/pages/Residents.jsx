import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ago, api, Badge, Card, Icon, KINDS, Kpis, LANGS, Loading, Logo, PageHead, Sample, Seg, ThemeSwitch, useApp, useLoad } from '../lib.jsx'
import { NetworkMap } from '../viz.jsx'

/* Control-room view of what residents have sent in. */
export function Reports() {
  const { data, error, reload } = useLoad('/reports', 10000)
  const topo = useLoad('/topology')
  const { user, toast } = useApp()
  const [filter, setFilter] = useState('open')
  const [pick, setPick] = useState(null)
  if (!data) return <Loading error={error} />
  const open = data.filter((r) => r.status !== 'closed')
  const rows = data.filter((r) => (filter === 'all' ? true : filter === 'open' ? r.status !== 'closed' : filter === 'unexplained' ? r.status === 'new' : r.status === filter))
  const close = async (r) => { try { await api(`/reports/${r.id}/close`, { method: 'POST' }); toast(`${r.ref} closed`); reload() } catch (e) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Residents" sub="Reports from the public, matched against the sensor alarms. A report with no alarm may be a leak too small for the sensors.">
        <Link className="btn primary" to="/report"><Icon name="pin" />Open the public page</Link>
      </PageHead>
      <Kpis items={[
        { label: 'Open reports', value: open.length, note: 'not yet closed' },
        { label: 'Matched to an alarm', tone: 'good', value: open.filter((r) => r.status === 'linked').length, note: 'sensor and resident agree' },
        { label: 'Unexplained', tone: 'warn', value: open.filter((r) => r.status === 'new').length, note: 'send someone to look' },
        { label: 'All time', value: data.length, note: 'stored in the database' },
      ]} />
      <div className="grid two-one">
        <Card title="Reports" aside={<Seg label="Filter reports" value={filter} onChange={setFilter} options={[['open', 'Open'], ['unexplained', 'Unexplained'], ['closed', 'Closed'], ['all', 'All']]} />}>
          <div className="table-wrap"><table>
            <thead><tr><th>Reference</th><th>Problem</th><th>Where</th><th>Note</th><th>Received</th><th>State</th><th /></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id} className={`click ${pick === r.id ? 'highlight' : ''}`} onClick={() => setPick(r.id)}>
                <td><code>{r.ref}</code> <Sample on={r.sample} /></td><td>{KINDS[r.kind]}</td><td>Junction {r.junction} · zone {r.zone + 1}</td><td className="wrap">{r.note || '—'}</td><td>{ago(r.created)}</td>
                <td>{r.incident_id ? <Link to={`/app/incidents/${r.incident_id}`}>Alarm #{r.incident_id}</Link> : <Badge status={r.status === 'new' ? 'unexplained' : r.status} />}</td>
                <td>{user.role !== 'viewer' && r.status !== 'closed' && <button className="btn sm" onClick={(e) => { e.stopPropagation(); close(r) }}>Close</button>}</td>
              </tr>))}</tbody>
          </table></div>
          {!rows.length && <p className="empty">No reports here.</p>}
        </Card>
        <Card title="Where they are">
          {topo.data ? <NetworkMap topo={topo.data} height={460} highlightZone={data.find((r) => r.id === pick)?.zone ?? null}
            pins={rows.slice(0, 60).map((r) => ({ junction: r.junction, tone: r.status === 'linked' ? 'linked' : r.status, title: `${r.ref}: ${KINDS[r.kind]}` }))} /> : <Loading error={topo.error} />}
        </Card>
      </div>
    </>
  )
}

/* ------------------------------------------------- public page, no sign-in */
const TEXT = {
  en: { title: 'Report a water problem', lead: 'Tap the map near your street, choose what you see, and send. No account needed.', what: 'What is wrong?', where: 'Where?', none: 'Tap your street on the map', junction: 'Junction',
    note: 'Anything else? (optional)', send: 'Send report', thanks: 'Report received', ref: 'Your reference', matched: 'Our sensors had already raised an alarm in your area.', unmatched: 'No sensor alarm covers this yet, so the control room will check it.',
    again: 'Report another', track: 'Track a report', check: 'Check', status: 'Supply status', normal: 'All zones are supplied normally.', zone: 'Zone', privacy: 'We store the place, the problem and your note. Do not type names or phone numbers.',
    kinds: { leak: 'Visible leak', no_water: 'No water', low_pressure: 'Low pressure', dirty_water: 'Dirty water' }, states: { checking: 'being checked', 'shutoff planned': 'shut-off planned', 'supply off': 'supply off' },
    rstate: { new: 'received, waiting for a check', linked: 'linked to a repair job', closed: 'closed' } },
  hi: { title: 'पानी की समस्या बताएँ', lead: 'नक्शे पर अपनी गली के पास छुएँ, समस्या चुनें और भेजें। खाता ज़रूरी नहीं।', what: 'क्या समस्या है?', where: 'कहाँ?', none: 'नक्शे पर अपनी गली चुनें', junction: 'जंक्शन',
    note: 'और कुछ? (वैकल्पिक)', send: 'रिपोर्ट भेजें', thanks: 'रिपोर्ट मिल गई', ref: 'आपका संदर्भ क्रमांक', matched: 'आपके इलाके में सेंसर पहले ही अलार्म दे चुके हैं।', unmatched: 'अभी कोई सेंसर अलार्म नहीं है, इसलिए नियंत्रण कक्ष जाँच करेगा।',
    again: 'एक और रिपोर्ट', track: 'रिपोर्ट की स्थिति देखें', check: 'देखें', status: 'जल आपूर्ति स्थिति', normal: 'सभी ज़ोन में आपूर्ति सामान्य है।', zone: 'ज़ोन', privacy: 'हम स्थान, समस्या और आपका नोट रखते हैं। नाम या फ़ोन नंबर न लिखें।',
    kinds: { leak: 'दिखता रिसाव', no_water: 'पानी नहीं', low_pressure: 'कम दबाव', dirty_water: 'गंदा पानी' }, states: { checking: 'जाँच जारी', 'shutoff planned': 'बंद करने की योजना', 'supply off': 'आपूर्ति बंद' },
    rstate: { new: 'प्राप्त, जाँच बाकी', linked: 'मरम्मत कार्य से जुड़ी', closed: 'बंद' } },
  mr: { title: 'पाण्याची समस्या कळवा', lead: 'नकाशावर तुमच्या गल्लीजवळ स्पर्श करा, समस्या निवडा आणि पाठवा. खाते लागत नाही.', what: 'काय समस्या आहे?', where: 'कुठे?', none: 'नकाशावर तुमची गल्ली निवडा', junction: 'जंक्शन',
    note: 'आणखी काही? (ऐच्छिक)', send: 'तक्रार पाठवा', thanks: 'तक्रार मिळाली', ref: 'तुमचा संदर्भ क्रमांक', matched: 'तुमच्या भागात सेन्सरने आधीच इशारा दिला आहे.', unmatched: 'अजून सेन्सरचा इशारा नाही, म्हणून नियंत्रण कक्ष तपासणी करेल.',
    again: 'आणखी एक तक्रार', track: 'तक्रारीची स्थिती पहा', check: 'पहा', status: 'पाणीपुरवठा स्थिती', normal: 'सर्व विभागांत पुरवठा सुरळीत आहे.', zone: 'विभाग', privacy: 'आम्ही ठिकाण, समस्या आणि तुमची टीप ठेवतो. नाव किंवा फोन नंबर लिहू नका.',
    kinds: { leak: 'दिसणारी गळती', no_water: 'पाणी नाही', low_pressure: 'कमी दाब', dirty_water: 'गढूळ पाणी' }, states: { checking: 'तपासणी सुरू', 'shutoff planned': 'बंद करण्याचे नियोजन', 'supply off': 'पुरवठा बंद' },
    rstate: { new: 'मिळाली, तपासणी बाकी', linked: 'दुरुस्ती कामाशी जोडली', closed: 'बंद' } },
}

export function PublicReport() {
  const { lang, setLang, toast } = useApp()
  const w = TEXT[lang]
  const pub = useLoad('/public')
  const status = useLoad('/public/status', 15000)
  const [kind, setKind] = useState('leak')
  const [junction, setJunction] = useState('')
  const [note, setNote] = useState('')
  const [sent, setSent] = useState(null)
  const [busy, setBusy] = useState(false)
  const [ref, setRef] = useState('')
  const [found, setFound] = useState(null)

  const t = pub.data?.topology
  const topo = t && {
    nodes: t.nodes.map(([x, y, zone, id]) => ({ id, x, y, zone, type: zone >= 0 ? 'Junction' : 'Tank' })),
    links: t.links.map(([a, b], i) => ({ id: `l${i}`, from: t.nodes[a][3], to: t.nodes[b][3] })),
  }
  const zone = topo?.nodes.find((n) => n.id === junction)?.zone
  const send = async (e) => {
    e.preventDefault(); setBusy(true)
    try { setSent(await api('/public/report', { method: 'POST', body: { kind, junction, note } })); setNote(''); status.reload() } catch (err) { toast(err.message, 'bad') } finally { setBusy(false) }
  }
  const track = async (e) => {
    e.preventDefault()
    try { setFound(await api(`/public/report/${encodeURIComponent(ref.trim())}`)) } catch (err) { setFound(null); toast(err.message, 'bad') }
  }
  const affected = status.data?.zones.filter((z) => z.state !== 'normal') || []
  return (
    <div className="public">
      <nav className="public-nav">
        <Link to="/" className="brand"><Logo />JalRakshak</Link>
        <div className="land-actions"><Seg label="Language" value={lang} onChange={setLang} options={Object.entries(LANGS)} /><ThemeSwitch /></div>
      </nav>
      <div className="public-body">
        <header><h1>{w.title}</h1><p className="muted">{w.lead}</p></header>
        <div className="grid two-one">
          <Card title={w.where} aside={<span className="muted">{junction ? `${w.junction} ${junction} · ${w.zone} ${zone + 1}` : w.none}</span>}>
            {topo ? <NetworkMap topo={topo} height="clamp(320px, 56vh, 600px)" show={{ zones: true }} selected={junction} dry={status.data?.junctions}
              pins={junction ? [{ junction, tone: 'new', title: w.where }] : []} onPick={(p) => p.kind === 'node' && p.zone >= 0 && setJunction(p.id)} /> : <Loading error={pub.error} />}
          </Card>
          <div className="stack">
            {sent ? <Card title={w.thanks} className="thanks">
              <p className="muted">{w.ref}</p><p className="ref">{sent.ref}</p>
              <p>{sent.matched ? w.matched : w.unmatched}</p>
              <button className="btn" onClick={() => { setSent(null); setJunction('') }}>{w.again}</button>
            </Card> : <Card title={w.what}>
              <form onSubmit={send}>
                <div className="kind-grid">{Object.keys(w.kinds).map((k) => <button type="button" key={k} aria-pressed={kind === k} className={kind === k ? 'on' : ''} onClick={() => setKind(k)}>{w.kinds[k]}</button>)}</div>
                <label className="field"><span>{w.note}</span><textarea rows="3" maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} /></label>
                <button className="btn primary wide lg" disabled={!junction || busy}>{busy ? <span className="spinner" /> : <Icon name="arrow" />}{w.send}</button>
                <p className="muted small">{w.privacy}</p>
              </form>
            </Card>}
            <Card title={w.status}>
              {affected.length ? <ul className="feed">{affected.map((z) => <li key={z.zone}><span className="dot red" /><span><b>{w.zone} {z.zone + 1}</b> {w.states[z.state]}</span></li>)}</ul> : <p className="muted">{w.normal}</p>}
            </Card>
            <Card title={w.track}>
              <form className="inline" onSubmit={track}><input aria-label={w.ref} placeholder="JR-XXXXXX" value={ref} maxLength={12} onChange={(e) => setRef(e.target.value)} /><button className="btn" disabled={ref.trim().length < 4}>{w.check}</button></form>
              {found && <p className="message">{found.ref}: {w.kinds[found.kind]}, {w.zone} {found.zone + 1} — <b>{w.rstate[found.status]}</b></p>}
            </Card>
          </div>
        </div>
      </div>
    </div>
  )
}
