const choicePickerFrames = Array.from(document.querySelectorAll('[data-choice-picker]'));

choicePickerFrames.forEach((frame) => {
      const trigger = frame.querySelector('.tone-select-trigger');
      const valueInput = frame.querySelector('input[type="hidden"]');
      const selectedLabel = frame.querySelector('[data-choice-label]');
      const options = Array.from(frame.querySelectorAll('.tone-option'));
      let clickPinnedOpen = false;

      const setMenuOpen = (isOpen, focusSelected = false) => {
        const isHistoryPicker = document.body.classList.contains('history-page');
        const availableOnRight = window.innerWidth - trigger.getBoundingClientRect().right;
        const menuWidth = Math.min(280, window.innerWidth - 32);
        frame.classList.toggle('opens-left', isOpen && !isHistoryPicker && availableOnRight < menuWidth + 12);
        if (isOpen) {
          choicePickerFrames.forEach((otherFrame) => {
            if (otherFrame !== frame && otherFrame.classList.contains('is-open')) {
              otherFrame.dispatchEvent(new Event('choice-picker:close'));
            }
          });
          document.dispatchEvent(new Event('choice-picker:open'));
        }
        frame.classList.toggle('is-open', isOpen);
        trigger.setAttribute('aria-expanded', String(isOpen));
        if (isOpen && focusSelected) {
          (options.find((option) => option.dataset.value === valueInput.value) ?? options[0])?.focus();
        }
      };

      frame.addEventListener('choice-picker:close', () => {
        clickPinnedOpen = false;
        setMenuOpen(false);
      });

      frame.addEventListener('mouseenter', () => setMenuOpen(true));
      frame.addEventListener('mouseleave', () => {
        if (!clickPinnedOpen && !options.includes(document.activeElement)) setMenuOpen(false);
      });
      frame.addEventListener('focusout', () => {
        setTimeout(() => {
          if (!frame.contains(document.activeElement)) {
            clickPinnedOpen = false;
            setMenuOpen(false);
          }
        }, 0);
      });

      trigger.addEventListener('click', (event) => {
        if (event.detail === 0) {
          if (!frame.classList.contains('is-open')) {
            clickPinnedOpen = true;
            setMenuOpen(true, true);
          }
          return;
        }

        clickPinnedOpen = !clickPinnedOpen;
        setMenuOpen(clickPinnedOpen);
      });
      trigger.addEventListener('keydown', (event) => {
        if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) {
          event.preventDefault();
          clickPinnedOpen = true;
          setMenuOpen(true, true);
        } else if (event.key === 'Escape') {
          clickPinnedOpen = false;
          setMenuOpen(false);
        }
      });

      options.forEach((option, index) => {
        option.addEventListener('click', () => {
          clickPinnedOpen = false;
          valueInput.value = option.dataset.value ?? '';
          valueInput.dispatchEvent(new Event('change', { bubbles: true }));
          selectedLabel.textContent = option.textContent.trim();
          options.forEach((item) => item.setAttribute('aria-selected', String(item === option)));
          setMenuOpen(false);
          trigger.focus();
        });

        option.addEventListener('keydown', (event) => {
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault();
            const direction = event.key === 'ArrowDown' ? 1 : -1;
            options[(index + direction + options.length) % options.length]?.focus();
          } else if (event.key === 'Home' || event.key === 'End') {
            event.preventDefault();
            options[event.key === 'Home' ? 0 : options.length - 1]?.focus();
          } else if (event.key === 'Escape') {
            event.preventDefault();
            clickPinnedOpen = false;
            setMenuOpen(false);
            trigger.focus();
          }
        });
      });

      document.addEventListener('pointerdown', (event) => {
        if (!frame.contains(event.target)) {
          clickPinnedOpen = false;
          setMenuOpen(false);
        }
      });
    });

document.addEventListener('guest-menu:open', () => {
  choicePickerFrames.forEach((frame) => {
    if (frame.classList.contains('is-open')) {
      frame.dispatchEvent(new Event('choice-picker:close'));
    }
  });
});
