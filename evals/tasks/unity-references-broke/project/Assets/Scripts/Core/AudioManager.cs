using UnityEngine;

namespace Ironvale.Core
{
    public class AudioManager : MonoBehaviour
    {
        public static AudioManager Instance { get; private set; }

        [SerializeField] private AudioSource musicSource;
        [SerializeField] private AudioSource sfxSource;

        private void Awake() => Instance = this;

        public void PlaySfx(AudioClip clip, float volume = 1f)
        {
            if (clip != null) sfxSource.PlayOneShot(clip, volume);
        }

        public void PlayMusic(AudioClip clip)
        {
            if (musicSource.clip == clip) return;
            musicSource.clip = clip;
            musicSource.Play();
        }
    }
}
