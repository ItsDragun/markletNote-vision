function initDiagramCBT(subjectTitle, questions) {
  let currentIdx = 0;
  let userAnswers = new Array(questions.length).fill(null);
  let submitted = false;
  let secondsLeft = 10 * 60;

  const qNumEl = document.getElementById("qNum");
  const qSubjEl = document.getElementById("qSubj");
  const qTextEl = document.getElementById("qText");
  const diagramBoxEl = document.getElementById("diagramBox");
  const optionsBoxEl = document.getElementById("optionsBox");
  const paletteEl = document.getElementById("palette");
  const scoreBannerEl = document.getElementById("scoreBanner");

  function renderPalette() {
    paletteEl.innerHTML = "";
    questions.forEach((q, idx) => {
      const b = document.createElement("button");
      b.className = "pal-btn";
      b.textContent = idx + 1;
      if (idx === currentIdx) b.classList.add("active");
      if (submitted) {
        b.classList.add(userAnswers[idx] === q.answer ? "rev-ok" : "rev-bad");
      } else if (userAnswers[idx] !== null) {
        b.classList.add("answered");
      }
      b.onclick = () => { currentIdx = idx; renderQuestion(); };
      paletteEl.appendChild(b);
    });
  }

  function selectAnswer(idx) {
    if (submitted) return;
    userAnswers[currentIdx] = idx;
    renderQuestion();
  }

  function renderQuestion() {
    const q = questions[currentIdx];
    qNumEl.textContent = `Question ${currentIdx + 1} of ${questions.length}`;
    qSubjEl.textContent = subjectTitle;
    qTextEl.textContent = q.text;

    if (q.diagram) {
      diagramBoxEl.style.display = "flex";
      diagramBoxEl.innerHTML = q.diagram;
    } else {
      diagramBoxEl.style.display = "none";
      diagramBoxEl.innerHTML = "";
    }

    optionsBoxEl.innerHTML = "";
    const letters = ["A", "B", "C", "D"];
    if (q.pictureOptions) {
      optionsBoxEl.className = "options pic-grid";
      q.pictureOptions.forEach((svg, idx) => {
        const btn = document.createElement("button");
        btn.className = "opt-btn pic-card";
        if (userAnswers[currentIdx] === idx) btn.classList.add("selected");
        if (submitted) {
          if (idx === q.answer) btn.classList.add("correct");
          else if (userAnswers[currentIdx] === idx) btn.classList.add("wrong");
        }
        btn.innerHTML = `<div class="pic-head">${letters[idx]}.</div>${svg}`;
        btn.onclick = () => selectAnswer(idx);
        optionsBoxEl.appendChild(btn);
      });
    } else {
      optionsBoxEl.className = "options";
      q.options.forEach((opt, idx) => {
        const btn = document.createElement("button");
        btn.className = "opt-btn";
        if (userAnswers[currentIdx] === idx) btn.classList.add("selected");
        if (submitted) {
          if (idx === q.answer) btn.classList.add("correct");
          else if (userAnswers[currentIdx] === idx) btn.classList.add("wrong");
        }
        btn.innerHTML = `<span class="opt-key">${letters[idx]}</span><span>${opt}</span>`;
        btn.onclick = () => selectAnswer(idx);
        optionsBoxEl.appendChild(btn);
      });
    }
    renderPalette();
  }

  document.getElementById("prevBtn").onclick = () => {
    if (currentIdx > 0) { currentIdx--; renderQuestion(); }
  };
  document.getElementById("nextBtn").onclick = () => {
    if (currentIdx < questions.length - 1) { currentIdx++; renderQuestion(); }
  };
  document.getElementById("submitBtn").onclick = () => {
    submitted = true;
    let score = 0;
    questions.forEach((q, idx) => { if (userAnswers[idx] === q.answer) score++; });
    scoreBannerEl.style.display = "block";
    scoreBannerEl.textContent = `Score: ${score} / ${questions.length} (${Math.round(score / questions.length * 100)}%)`;
    renderQuestion();
  };
  document.getElementById("resetBtn").onclick = () => {
    submitted = false;
    userAnswers = new Array(questions.length).fill(null);
    currentIdx = 0;
    scoreBannerEl.style.display = "none";
    renderQuestion();
  };

  setInterval(() => {
    if (submitted || secondsLeft <= 0) return;
    secondsLeft--;
    const m = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
    const s = String(secondsLeft % 60).padStart(2, "0");
    document.getElementById("timer").textContent = `${m}:${s}`;
  }, 1000);

  renderQuestion();
}
