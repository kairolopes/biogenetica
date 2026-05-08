const BASE_PATH = (window.__BASE_PATH__ || '').replace(/\/$/, '');
const api = (path) => `${BASE_PATH}${path}`;
const form = document.getElementById('analysis-form');
const messages = document.getElementById('messages');
const report = document.getElementById('report');
const copyBtn = document.getElementById('copy-report');
const caseList = document.getElementById('case-list');
const openHtml = document.getElementById('open-html');
const downloadMd = document.getElementById('download-md');
const downloadJson = document.getElementById('download-json');
const hostBadge = document.getElementById('host-badge');
if (hostBadge && window.__APP_ORIGIN_LABEL__) hostBadge.textContent = window.__APP_ORIGIN_LABEL__;

function addMessage(role, text) {
  const article = document.createElement('article');
  article.className = `message ${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;
  article.appendChild(bubble);
  messages.appendChild(article);
  messages.scrollTop = messages.scrollHeight;
}

async function fileToText(file) {
  return await file.text();
}

function setDownloads(caseSummary) {
  if (!caseSummary) {
    [openHtml, downloadMd, downloadJson].forEach((el) => {
      el.classList.add('disabled');
      el.href = '#';
    });
    return;
  }
  openHtml.classList.remove('disabled');
  downloadMd.classList.remove('disabled');
  downloadJson.classList.remove('disabled');
  openHtml.href = caseSummary.export_html_url;
  downloadMd.href = caseSummary.export_markdown_url;
  downloadJson.href = caseSummary.export_json_url;
}

function renderCaseList(cases) {
  if (!cases.length) {
    caseList.textContent = 'Nenhum caso salvo ainda.';
    return;
  }
  caseList.innerHTML = '';
  cases.forEach((item) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'case-item';
    btn.innerHTML = `<strong>${item.case_code}</strong><span>${item.filename}</span><small>${item.created_at} · ${item.priority_count} priorizadas</small>`;
    btn.addEventListener('click', () => loadCase(item.id));
    caseList.appendChild(btn);
  });
}

async function refreshCases() {
  const res = await fetch(api('/api/cases'));
  const data = await res.json();
  if (data.ok) renderCaseList(data.cases || []);
}

async function loadCase(id) {
  const res = await fetch(api(`/api/cases/${id}`));
  const data = await res.json();
  if (!data.ok) {
    addMessage('assistant', `Não consegui abrir o caso ${id}.`);
    return;
  }
  const c = data.case;
  report.textContent = c.analysis.report_markdown;
  setDownloads({
    export_html_url: c.export_html_url,
    export_markdown_url: c.export_markdown_url,
    export_json_url: c.export_json_url
  });
  addMessage('assistant', `Caso ${c.case_code} carregado do histórico.`);
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const fileInput = document.getElementById('file');
  const file = fileInput.files[0];
  if (!file) {
    addMessage('assistant', 'Você precisa escolher um arquivo .vcf ou .tsv primeiro.');
    return;
  }

  const context = {
    case_code: document.getElementById('case_code').value.trim(),
    patient_label: document.getElementById('patient_label').value.trim(),
    phenotype: document.getElementById('phenotype').value.trim(),
    clinical_hypothesis: document.getElementById('clinical_hypothesis').value.trim(),
    sample_type: document.getElementById('sample_type').value.trim(),
    sequencing_type: document.getElementById('sequencing_type').value.trim(),
    reference_genome: document.getElementById('reference_genome').value.trim(),
  };

  addMessage('user', `Arquivo enviado: ${file.name}`);
  addMessage('assistant', 'Lendo estrutura do arquivo, gerando análise e salvando o caso...');
  report.textContent = 'Processando...';
  setDownloads(null);

  try {
    const content = await fileToText(file);
    const response = await fetch(api('/api/analyze'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: file.name, content, context })
    });
    const data = await response.json();
    if (!data.ok) throw new Error(data.error || 'Falha desconhecida.');
    const analysis = data.analysis;
    const savedCase = data.case;
    const priorityCount = analysis.prioritized_variants?.length || 0;
    addMessage('assistant', `Análise concluída. Caso ${savedCase.case_code} salvo. Tipo detectado: ${analysis.file_type}. Variantes priorizadas: ${priorityCount}.`);
    report.textContent = analysis.report_markdown;
    setDownloads(savedCase);
    await refreshCases();
    form.reset();
  } catch (error) {
    addMessage('assistant', `Não consegui analisar o arquivo: ${error.message}`);
    report.textContent = 'Falha na análise.';
  }
});

copyBtn.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(report.textContent);
    copyBtn.textContent = 'Copiado';
    setTimeout(() => { copyBtn.textContent = 'Copiar'; }, 1200);
  } catch {
    copyBtn.textContent = 'Falhou';
    setTimeout(() => { copyBtn.textContent = 'Copiar'; }, 1200);
  }
});

refreshCases();
