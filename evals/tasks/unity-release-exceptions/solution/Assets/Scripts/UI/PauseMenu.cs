using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

namespace Ironvale.UI
{
    public class PauseMenu : MonoBehaviour
    {
        [SerializeField] private GameObject panel;

        private void Update()
        {
            bool escape = Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame;
            bool start = Gamepad.current != null && Gamepad.current.startButton.wasPressedThisFrame;
            if (escape || start) Toggle();
        }

        public void Toggle()
        {
            bool open = !panel.activeSelf;
            panel.SetActive(open);
            Time.timeScale = open ? 0f : 1f;
        }

        public void QuitToMenu()
        {
            Time.timeScale = 1f;
            SceneManager.LoadScene("MainMenu");
        }
    }
}
