/**
 * RTL Mushaf board renderer with clickable audio chunks, active-ayah highlight,
 * playing-chunk highlight, and ornate Arabic ayah-end markers ﴿١﴾.
 */

const ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩';

export function toArabicDigits(number) {
  return String(number)
    .split('')
    .map((d) => ARABIC_DIGITS[Number(d)] ?? d)
    .join('');
}

export class MushafView {
  constructor(containerEl, { onChunkClick = null } = {}) {
    this._el = containerEl;
    this._onChunkClick = onChunkClick;
    this._pixelSize = 32;

    this._el.addEventListener('click', (event) => {
      if (!this._onChunkClick) return;
      const btn = event.target.closest('button[data-chunk-index]');
      if (!btn || !this._el.contains(btn)) return;
      const idx = Number.parseInt(btn.dataset.chunkIndex ?? '', 10);
      if (!Number.isNaN(idx)) {
        this._onChunkClick(idx);
      }
    });
  }

  setPixelSize(pixelSize) {
    this._pixelSize = Math.trunc(Number(pixelSize));
    this._el.style.setProperty('--mushaf-font-size', `${this._pixelSize}px`);
  }

  renderAyat({
    revealed = [],
    currentAyah = 1,
    completed = false,
    showMarkers = true,
    playingRange = null,
    clickableChunks = false,
    scrollToBottom = true,
  }) {
    const prevScrollTop = this._el.scrollTop;
    this._el.replaceChildren();

    if (revealed.length === 0) {
      this._el.removeAttribute('title');
      const empty = document.createElement('div');
      empty.className = 'mushaf-empty';
      empty.textContent = 'Ayo mulai! Pilih potongan ayat pertama di bawah ini 👇';
      this._el.appendChild(empty);
      return;
    }

    if (clickableChunks) {
      this._el.title = 'Ketuk potongan ayat untuk mendengarkan ulang suaranya';
    } else {
      this._el.removeAttribute('title');
    }

    const paragraph = document.createElement('div');
    paragraph.className = 'mushaf-rtl';
    paragraph.dir = 'rtl';
    paragraph.lang = 'ar';
    paragraph.appendChild(document.createTextNode('\u200F'));

    // Group revealed chunks by ayah number
    const groups = [];
    for (const chunk of revealed) {
      const lastGroup = groups[groups.length - 1];
      if (lastGroup && lastGroup.ayah === chunk.ayah) {
        lastGroup.items.push(chunk);
      } else {
        groups.push({ ayah: chunk.ayah, items: [chunk] });
      }
    }

    for (let gi = 0; gi < groups.length; gi += 1) {
      const { ayah, items } = groups[gi];
      const isCurrentAyah = !completed && ayah === currentAyah;

      for (let i = 0; i < items.length; i += 1) {
        const chunk = items[i];
        const isPlaying =
          playingRange !== null &&
          chunk.index >= playingRange[0] &&
          chunk.index <= playingRange[1];

        const node = clickableChunks
          ? document.createElement('button')
          : document.createElement('span');

        if (clickableChunks) {
          node.type = 'button';
          node.dataset.chunkIndex = String(chunk.index);
          node.setAttribute('aria-label', `Dengarkan potongan ayat: ${chunk.text}`);
        }

        node.className = 'mushaf-chunk';
        if (clickableChunks) node.classList.add('is-clickable');
        if (isPlaying) {
          node.classList.add('is-playing');
        } else if (isCurrentAyah) {
          node.classList.add('is-current-ayah');
        }
        node.textContent = chunk.text;
        paragraph.appendChild(node);

        if (i < items.length - 1) {
          if (isCurrentAyah) {
            const sep = document.createElement('span');
            sep.className = 'mushaf-sep is-current-ayah';
            sep.textContent = ' ';
            paragraph.appendChild(sep);
          } else {
            paragraph.appendChild(document.createTextNode(' '));
          }
        }
      }

      const lastChunk = items[items.length - 1];
      if (showMarkers && lastChunk.isAyahEnd) {
        paragraph.appendChild(document.createTextNode(' '));
        const marker = document.createElement('span');
        marker.className = 'ayah-marker';
        marker.textContent = `\uFD3F${toArabicDigits(ayah)}\uFD3E`;
        paragraph.appendChild(marker);
      }

      if (gi < groups.length - 1) {
        paragraph.appendChild(document.createTextNode(' '));
      }
    }

    if (!completed) {
      paragraph.appendChild(document.createTextNode(' '));
      const ellipsis = document.createElement('span');
      ellipsis.className = 'mushaf-ellipsis';
      ellipsis.setAttribute('aria-hidden', 'true');
      ellipsis.textContent = '•••';
      paragraph.appendChild(ellipsis);
    }

    this._el.appendChild(paragraph);

    if (scrollToBottom) {
      this._el.scrollTop = this._el.scrollHeight;
    } else {
      this._el.scrollTop = Math.min(prevScrollTop, this._el.scrollHeight);
    }
  }
}
