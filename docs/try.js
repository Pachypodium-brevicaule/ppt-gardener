const lang = document.documentElement.lang
const t = (en, ko) => lang === 'ko' ? ko : en
const viewer = document.querySelector('.stage')
const steps = document.querySelectorAll('button[data-step]')
const slides = [...document.querySelectorAll('.slides a')]
const language = document.querySelector('#language')
const base = language.getAttribute('href')
const hints = {
  request: {
    rough: t('Select the bracketed request to see the experiment in the same rectangle.',
      '대괄호 안의 요청을 눌러 보세요. 같은 자리에 실험이 나타납니다.'),
    active: t('Choose a force and press Push off. Watch the speed after the astronaut leaves the wall.',
      '미는 힘을 고르고 ‘벽 밀기’를 누르세요. 발이 벽에서 떨어진 뒤의 속력을 관찰해 보세요.')
  },
  years: {
    rough: t('The chart shows six years of sales. Its notes are packed into one paragraph.',
      '매출 차트 옆에 6년치 설명이 한 문단으로 붙어 있습니다.'),
    structured: t('Each year now lines up with its sales figure and the matching explanation.',
      '연도, 매출, 주요 사건을 한 줄씩 맞춰 놓았습니다.'),
    active: document.querySelector('#hint').textContent
  },
  compare: {
    rough: t('The report lists stops, downtime and replacement parts for seven machines in prose.',
      '설비 7대의 정지 횟수와 시간, 교체 부품 수가 줄글에 섞여 있습니다.'),
    structured: t('The same 28 numbers now fit in an editable PowerPoint table.',
      '수치 28개를 파워포인트에서 편집할 수 있는 표로 정리했습니다.'),
    active: t('Select Mill and Vision system to compare downtime. A third row replaces the first.',
      'Mill과 Vision system 두 행을 눌러 총 정지 시간을 비교해 보세요. 세 번째 행을 고르면 첫 번째 선택이 바뀝니다.')
  },
  gallery: {
    rough: t('Nine photos overlap. The report text sits beside them.',
      '사진 9장이 서로 겹칩니다. 오른쪽에는 참관 메모가 있습니다.'),
    structured: t('All nine photos fit in a grid. The title and notes stay editable.',
      '사진 9장을 세 줄로 맞췄습니다. 제목과 참관 메모는 그대로 편집할 수 있습니다.'),
    active: t('Choose a thumbnail or use the arrows. Only the photo area changes.',
      '작은 사진이나 화살표를 눌러 보세요. 사진이 있는 영역만 바뀝니다.')
  }
}

// Fit the HTML region to the same coordinates as the 1280 × 720 source slide.
// On narrow screens the stylesheet gives the region the full available width.
const resize = new ResizeObserver(entries => {
  for (const {target, contentRect} of entries) {
    if (contentRect.width) target.firstElementChild.style.transform = 'scale(' + contentRect.width / 1280 + ')'
  }
})
for (const page of viewer.querySelectorAll('section')) resize.observe(page)

function show(step) {
  const selected = slides.find(a => a.hash === location.hash) || slides[0]
  const id = selected.hash.slice(1)
  const request = id === 'request'
  document.getElementById('request-steps').hidden = !request
  document.getElementById('report-steps').hidden = request
  if (!step) step = request ? 'rough' : viewer.dataset.reportStep || 'active'
  if (!request) viewer.dataset.reportStep = step
  viewer.dataset.step = step
  for (const link of slides) {
    link.setAttribute('aria-current', String(link === selected))
    const page = document.getElementById('case-' + link.hash.slice(1))
    page.hidden = link !== selected
    const img = page.querySelector('.source')
    if (img && !page.hidden) {
      const source = (step === 'rough' ? 'rough' : 'structured') + (id === 'gallery' ? 1 : 2)
      img.src = t('', '../') + source + '.png'
    }
  }
  for (const button of steps) button.setAttribute('aria-pressed', String(button.dataset.step === step))
  document.getElementById('tip').textContent = request || step === 'active' ? t('Try it', '직접 해보기') : t('On this slide', '슬라이드 설명')
  document.getElementById('hint').textContent = hints[id][step]
  document.getElementById('result').hidden = id !== 'compare' || step !== 'active'
  language.href = base + selected.hash
  for (const area of viewer.querySelectorAll('[tabindex]')) area.scrollTop = 0
}

for (const button of steps) button.addEventListener('click', () => show(button.dataset.step))
document.getElementById('prompt').addEventListener('click', event => {
  show('active')
  if (!event.detail) document.getElementById('request-frame').contentDocument?.getElementById('push')?.focus({preventScroll:true})
})
window.addEventListener('hashchange', () => show())
show()

const full = document.getElementById('expand')
full.hidden = !document.fullscreenEnabled
full.addEventListener('click', async () => {
  try { await viewer.requestFullscreen() }
  catch { full.hidden = true }
})

// Derive both text layouts from the same records as the clickable chart.
const years = document.getElementById('years-frame')
function notes() {
  const seed = years.contentDocument?.getElementById('seed')
  if (!seed) return
  const host = document.getElementById('year-notes')
  const {items,title:series,unit} = JSON.parse(seed.textContent)[lang]
  const plot = document.getElementById('plot')
  const high = Math.max(...items.map(item => item.value))
  plot.replaceChildren()
  plot.dataset.title = series + ' (' + unit + ')'
  host.replaceChildren()
  for (const {year,value,heading,detail} of items) {
    const bar = document.createElement('span')
    bar.style.height = 100 * value / high + '%'
    bar.dataset.year = year
    bar.dataset.value = t(value / 10,value)
    plot.append(bar)
    const entry = document.createElement('div')
    entry.className = 'entry'
    const label = document.createElement('b')
    label.textContent = t(year, year + '년')
    const title = document.createElement('strong')
    title.textContent = heading
    const text = document.createElement('p')
    text.textContent = detail
    entry.append(label, ' ', title, ' ', text)
    host.append(entry, ' ')
  }
}
years.addEventListener('load', notes)
notes()

// The embedded table reports the absolute difference. Also explain its direction.
const table = document.getElementById('compare-frame')
let observed
function explain() {
  const doc = table.contentDocument
  if (!doc?.querySelector('tbody') || doc === observed) return
  observed = doc
  const result = document.getElementById('result')
  function update() {
    const [a,b] = [...doc.querySelectorAll('tr[aria-selected="true"]')].map(row => ({
      name:row.cells[0].textContent, value:Number(row.cells[2].textContent)
    })).sort((a,b) => b.value - a.value)
    if (!a) result.textContent = ''
    else if (!b) result.textContent = t(
      a.name + ' · ' + a.value + ' min. Pick another row.',
      a.name + ' · ' + a.value + '분. 비교할 행을 선택하세요.')
    else result.textContent = a.name + ' − ' + b.name + ' = ' + (a.value-b.value) + t(' min', '분')
  }
  new MutationObserver(update).observe(doc.body,{attributes:true,attributeFilter:['data-selected']})
  update()
}
table.addEventListener('load', explain)
explain()
