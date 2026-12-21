(() => {
  const bind = (button, edition, play = false) => {
    button.addEventListener('click', () => {
      const port = edition === 'private' ? 17658 : 17656;
      window.open('http://127.0.0.1:' + port + (play ? '/play' : '/'), '_blank', 'noopener,noreferrer');
    });
    return button;
  };
  window.ElysiumUpdate = Object.freeze({
    button(edition, play = false) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = play ? 'Set up Play apps' : 'Check for updates';
      button.title = 'Use the Elysium desktop launcher to enable updates';
      return bind(button, edition, play);
    }
  });
  const button = document.getElementById('elysiumUpdate');
  if (button) bind(button, 'public');
  const play = document.getElementById('elysiumPlaySetup');
  if (play) bind(play, 'public', true);
})();
