using UnityEngine;
using UnityEngine.SceneManagement;

namespace Ironvale.UI
{
    public class PauseMenu : MonoBehaviour
    {
        [SerializeField] private GameObject panel;

        private void Update()
        {
            if (Input.GetKeyDown(KeyCode.Escape)) Toggle();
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
