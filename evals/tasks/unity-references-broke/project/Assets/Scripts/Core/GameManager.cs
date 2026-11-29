using UnityEngine;
using UnityEngine.SceneManagement;

namespace Ironvale.Core
{
    public class GameManager : MonoBehaviour
    {
        public static GameManager Instance { get; private set; }

        [SerializeField] private string firstLevel = "Level01";
        [SerializeField] private float respawnDelay = 2f;

        public int Gold { get; private set; }

        private void Awake()
        {
            if (Instance != null) { Destroy(gameObject); return; }
            Instance = this;
            DontDestroyOnLoad(gameObject);
        }

        public void AddGold(int amount) => Gold += amount;

        public void StartNewGame()
        {
            Gold = 0;
            SceneManager.LoadScene(firstLevel);
        }

        public void PlayerDied() => Invoke(nameof(ReloadLevel), respawnDelay);

        private void ReloadLevel() => SceneManager.LoadScene(SceneManager.GetActiveScene().buildIndex);
    }
}
