const $ = (id) => document.getElementById(id);
const selectFields = ['province','regional_cluster','beneficiary_category','delivery_transport_mode'];
let modelReady = false;
let historyRows = [];
let historicalProfiles = [];

function showMessage(message, type='info') {
  const el = $('uploadMessage');
  el.textContent = message;
  el.style.color = type === 'error' ? '#b54747' : type === 'success' ? '#16845b' : '#748196';
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
}
function fillSelect(id, values, placeholderText) {
  const select = $(id);
  select.innerHTML = '';
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = placeholderText;
  select.appendChild(placeholder);
  [...new Set(values)].sort((a,b)=>String(a).localeCompare(String(b),'id')).forEach(value => {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = value;
    select.appendChild(option);
  });
  select.disabled = values.length === 0;
}
function renderMetrics(metrics) {
  const container = $('metricsList');
  container.innerHTML = '';
  if (!Array.isArray(metrics) || !metrics.length) {
    container.innerHTML = '<div class="empty-state">Metadata belum memuat metrik evaluasi.</div>';
    return;
  }
  metrics.forEach(row => {
    const wrap = document.createElement('div');
    wrap.className = 'metric-row';
    const name = row.Model || row.model || row.metric || 'Metrik';
    const vals = Object.entries(row).filter(([k]) => !['Model','model'].includes(k))
      .map(([k,v]) => `${k}: ${typeof v === 'number' ? v.toFixed(4) : v}`).join(' · ');
    wrap.innerHTML = `<span>${escapeHtml(name)}</span><b>${escapeHtml(vals)}</b>`;
    container.appendChild(wrap);
  });
}
function matchingProfiles(untilField) {
  const fields = selectFields.slice(0, selectFields.indexOf(untilField) + 1);
  return historicalProfiles.filter(profile =>
    fields.every(field => !$(field).value || String(profile[field]) === $(field).value)
  );
}
function updateCascade(changedField) {
  const order = selectFields.indexOf(changedField);
  for (let i = order + 1; i < selectFields.length; i++) {
    const id = selectFields[i];
    const labels = {
      regional_cluster:'Pilih cluster yang tersedia untuk provinsi ini',
      beneficiary_category:'Pilih kategori penerima yang tersedia',
      delivery_transport_mode:'Pilih moda yang tersedia untuk kombinasi ini'
    };
    fillSelect(id, [], labels[id]);
  }
  const nextIndex = order + 1;
  if (nextIndex < selectFields.length) {
    const nextId = selectFields[nextIndex];
    const options = [...new Set(matchingProfiles(changedField).map(p => p[nextId]))];
    const labels = {
      regional_cluster:'Pilih regional cluster',
      beneficiary_category:'Pilih kategori penerima',
      delivery_transport_mode:'Pilih moda transportasi'
    };
    fillSelect(nextId, options, labels[nextId]);
  }
  updateHistoricalPreview();
}
function currentProfile() {
  if (!selectFields.every(id => $(id).value)) return null;
  return historicalProfiles.find(p => selectFields.every(id => String(p[id]) === $(id).value)) || null;
}
function updateHistoricalPreview() {
  const profile = currentProfile();
  if (!profile) {
    $('autoDistance').textContent = '—';
    $('autoCapacity').textContent = '—';
    $('autoCount').textContent = '—';
    $('historicalHint').textContent = 'Pilih provinsi, cluster, kategori penerima, dan moda untuk melihat data historis yang cocok.';
    $('predictBtn').disabled = true;
    return;
  }
  $('autoDistance').textContent = `${Number(profile.median_delivery_distance_km).toLocaleString('id-ID')} km`;
  $('autoCapacity').textContent = `${Number(profile.median_kitchen_daily_capacity_portions).toLocaleString('id-ID')} porsi/hari`;
  $('autoCount').textContent = `${Number(profile.sample_count).toLocaleString('id-ID')} baris`;
  $('historicalHint').textContent = `Median waktu transit historis kelompok ini: ${Number(profile.median_transit_time_minutes).toLocaleString('id-ID')} menit. Angka ini pembanding historis, bukan hasil prediksi AI.`;
  $('departure_datetime').disabled = false;
  $('predictBtn').disabled = !modelReady || !$('departure_datetime').value;
}
function renderReady(data) {
  modelReady = true;
  historicalProfiles = Array.isArray(data.historical_profiles) ? data.historical_profiles : [];
  $('topStatus').innerHTML = '<span class="status-dot"></span> Model siap digunakan';
  $('metricModel').textContent = 'Aktif';
  $('metricMetadata').textContent = 'Terbaca';
  $('modelNameInfo').textContent = data.model_name || 'Pipeline model';
  renderMetrics(data.metrics || []);
  fillSelect('province', [...new Set(historicalProfiles.map(p=>p.province))], 'Pilih provinsi tujuan');
  ['regional_cluster','beneficiary_category','delivery_transport_mode'].forEach((id,i) => {
    const prompts = ['Pilih regional cluster','Pilih kategori penerima','Pilih moda transportasi'];
    fillSelect(id, [], prompts[i]);
  });
  $('departure_datetime').disabled = false;
  $('predictBtn').disabled = true;
  $('historicalHint').textContent = historicalProfiles.length
    ? `Metadata memuat ${historicalProfiles.length.toLocaleString('id-ID')} kombinasi historis yang benar-benar tersedia di dataset.`
    : 'Metadata tidak memuat profil historis. Ekspor ulang dari notebook revisi.';
}
async function loadStatus() {
  try {
    const res = await fetch('/api/status');
    const data = await res.json();
    if (data.loaded) renderReady(data);
  } catch (e) {}
}
$('province').addEventListener('change', () => updateCascade('province'));
$('regional_cluster').addEventListener('change', () => updateCascade('regional_cluster'));
$('beneficiary_category').addEventListener('change', () => updateCascade('beneficiary_category'));
$('delivery_transport_mode').addEventListener('change', updateHistoricalPreview);
$('departure_datetime').addEventListener('change', updateHistoricalPreview);

$('bundleFile').addEventListener('change', e => $('bundleName').textContent = e.target.files[0]?.name || 'Belum ada file dipilih');
$('modelFile').addEventListener('change', e => $('modelName').textContent = e.target.files[0]?.name || 'Belum ada file dipilih');
$('jsonFile').addEventListener('change', e => $('jsonName').textContent = e.target.files[0]?.name || 'Belum ada file dipilih');

$('loadArtifacts').addEventListener('click', async () => {
  const bundle = $('bundleFile').files[0], model = $('modelFile').files[0], json = $('jsonFile').files[0];
  if (!bundle || !model || !json) return showMessage('Pilih kedua file .pkl dan satu file .json terlebih dahulu.', 'error');
  const fd = new FormData();
  fd.append('bundle_pkl', bundle);
  fd.append('model_pkl', model);
  fd.append('metadata_json', json);
  $('loadArtifacts').disabled = true;
  showMessage('Sedang memuat model dan membaca profil historis...');
  try {
    const res = await fetch('/api/upload-artifacts', {method:'POST', body:fd});
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.message || 'Gagal memuat file.');
    const status = await (await fetch('/api/status')).json();
    renderReady(status);
    showMessage(data.message, 'success');
    $('prediction').scrollIntoView({behavior:'smooth',block:'start'});
  } catch (err) {
    showMessage(err.message, 'error');
  } finally {
    $('loadArtifacts').disabled = false;
  }
});

$('predictionForm').addEventListener('submit', async e => {
  e.preventDefault();
  if (!modelReady) return showMessage('Impor model dan metadata terlebih dahulu.', 'error');
  if (!currentProfile()) return showMessage('Pilih kombinasi yang tersedia pada data historis.', 'error');
  if (!$('departure_datetime').value) return showMessage('Masukkan waktu keberangkatan untuk menghitung estimasi waktu tiba.', 'error');
  const payload = {};
  selectFields.forEach(id => payload[id] = $(id).value);
  $('predictBtn').disabled = true;
  $('predictBtn').textContent = 'Menghitung...';
  try {
    const res = await fetch('/api/predict', {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.message || 'Prediksi gagal.');
    $('predictionResult').classList.remove('hidden');
    $('resultMinutes').textContent = Number(data.predicted_transit_time_minutes).toLocaleString('id-ID');
    $('resultFormatted').textContent = data.formatted_duration;
    $('resultModel').textContent = data.model_name;
    const departure = new Date($('departure_datetime').value);
    const arrival = new Date(departure.getTime() + Number(data.predicted_transit_time_minutes) * 60000);
    const arrivalText = arrival.toLocaleString('id-ID', {dateStyle:'medium', timeStyle:'short'});
    $('resultArrival').textContent = arrivalText;
    $('resultHistorical').textContent = `${Number(data.historical_median_transit_time_minutes).toLocaleString('id-ID')} menit`;
    $('resultDistance').textContent = `${Number(data.historical_median_distance_km).toLocaleString('id-ID')} km`;
    $('resultCount').textContent = `${Number(data.historical_sample_count).toLocaleString('id-ID')} baris`;
    $('resultInterpretation').textContent = data.interpretation;
    addHistory(data, arrivalText);
    $('predictionResult').scrollIntoView({behavior:'smooth',block:'nearest'});
  } catch(err) {
    showMessage(err.message, 'error');
  } finally {
    $('predictBtn').disabled = false;
    $('predictBtn').innerHTML = 'Hitung Estimasi <span>→</span>';
  }
});
function addHistory(data, arrivalText) {
  const item = {
    time:new Date().toLocaleTimeString('id-ID',{hour:'2-digit',minute:'2-digit'}),
    input:data.input, minutes:data.predicted_transit_time_minutes,
    historicalDistance:data.historical_median_distance_km,
    arrival:arrivalText
  };
  historyRows.unshift(item);
  const body = $('historyBody');
  body.innerHTML = '';
  historyRows.forEach(row => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${row.time}</td><td>${escapeHtml(row.input.province)}</td><td>${escapeHtml(row.input.regional_cluster)}</td><td>${escapeHtml(row.input.beneficiary_category)}</td><td>${escapeHtml(row.input.delivery_transport_mode)}</td><td>${Number(row.historicalDistance).toLocaleString('id-ID')} km</td><td><strong>${Number(row.minutes).toLocaleString('id-ID')} menit</strong></td><td>${escapeHtml(row.arrival)}</td>`;
    body.appendChild(tr);
  });
}
$('clearHistory').addEventListener('click', () => {
  historyRows = [];
  $('historyBody').innerHTML = '<tr><td colspan="8" class="empty-state">Belum ada prediksi pada sesi ini.</td></tr>';
});
loadStatus();
