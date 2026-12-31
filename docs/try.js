const ko = document.documentElement.lang === 'ko'
const pages = [...document.querySelectorAll('main section')]
function route() {
  const current = location.hash === '#compare' ? 'compare' : 'gallery'
  for (const page of pages) {
    page.hidden = page.id !== current
    document.getElementById('link-' + page.id).setAttribute('aria-current',String(!page.hidden))
  }
}
for (const [index, page] of pages.entries()) {
  const still = page.querySelector('.paper')
  const frame = page.querySelector('iframe')
  const hint = page.querySelector('.lead p')
  hint.setAttribute('aria-live', 'polite')
  const instructions = {
    active: hint.textContent,
    rough: index
      ? (ko ? '7대의 기록이 줄글에 섞여 있습니다. 02 정렬을 눌러 같은 수치를 표로 확인하세요.' : 'Seven machines are described in prose. Choose 02 Layout to see the same figures in a table.')
      : (ko ? '현장 사진 9장이 서로 겹쳐 있습니다. 02 정렬을 눌러 한눈에 보세요.' : 'Nine photos overlap on the original slide. Choose 02 Layout to see the full set.'),
    structured: index
      ? (ko ? '28개 수치를 편집 가능한 표에 정리했습니다. 두 설비의 정지 시간을 비교하려면 03 HTML을 선택하세요.' : 'All 28 figures now fit in an editable table. Choose 03 Interactive to compare total downtime.')
      : (ko ? '사진 9장을 3×3으로 정리했습니다. 한 장씩 넘기려면 03 HTML을 선택하세요.' : 'Nine photos now fit in a 3 × 3 grid. Choose 03 Interactive to browse the gallery.')
  }
  const steps = page.querySelectorAll('[data-step]')
  for (const button of steps) button.addEventListener('click',() => {
    const step = button.dataset.step
    const mobileTable = index && step!=='active' && window.matchMedia('(max-width:720px)').matches
    hint.textContent = instructions[step] + (mobileTable ? (ko ? ' 좌우로 밀어서 보세요.' : ' Swipe sideways to read.') : '')
    still.scrollLeft = 0
    for (const node of steps) node.setAttribute('aria-pressed',String(node===button))
    still.hidden = step === 'active'
    frame.hidden = !still.hidden
    if (index === 1) document.querySelector('#result').hidden = frame.hidden
    if (!still.hidden) {
      const img = still.querySelector('img')
      img.src = (ko ? '../' : '') + step + (index+1) + '.png'
      img.alt = button.textContent.trim() + (index ? ' — Line 3 downtime report' : ' — Factory automation')
    }
  })
  const link = document.getElementById('link-' + page.id)
  link.addEventListener('click',e => {
    e.preventDefault()
    if (location.hash !== '#' + page.id) history.pushState({},'',link.hash)
    route()
  })
}
route()
window.addEventListener('popstate',route)
window.addEventListener('hashchange',route)
const table = document.getElementById('compare-frame')
function explain() {
  const doc = table.contentDocument
  if (!doc || !doc.querySelector('tbody')) return
  const result = document.getElementById('result')
  const update = () => {
    const picked = [...doc.querySelectorAll('tr[aria-selected="true"]')].map(row =>
      ({name:row.cells[0].innerText, value:Number(row.cells[2].innerText)})).sort((a,b)=>b.value-a.value)
    const [a,b] = picked
    const label = ko ? '총 정지 시간' : 'Total downtime'
    if (!a) {result.textContent='';return}
    if (!b) {result.textContent = ko ? a.name+'의 '+label+'은 '+a.value+'분입니다.' : label+' for '+a.name+' was '+a.value+' min.'; return}
    result.textContent = ko ?
      a.name+'의 '+label+'이 '+b.name+'보다 '+(a.value-b.value)+'분 더 깁니다. ('+a.value+'분 − '+b.value+'분)' :
      a.name+' had '+(a.value-b.value)+' min more downtime than '+b.name+' ('+a.value+' − '+b.value+' min).'
  }
  new MutationObserver(update).observe(doc.body,{attributes:true,attributeFilter:['data-selected']})
  update()
}
table.addEventListener('load',explain)
explain()

if(location.hash)window.addEventListener('load',()=>requestAnimationFrame(()=>scrollTo(0,0)))
