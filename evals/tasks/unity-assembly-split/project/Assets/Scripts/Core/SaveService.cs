using System.IO;
using UnityEngine;

namespace Ironvale.Core
{
    [System.Serializable]
    public class SaveData
    {
        public int gold;
        public string lastLevel;
        public string[] inventory;
    }

    public static class SaveService
    {
        private static string SavePath => Path.Combine(Application.persistentDataPath, "save.json");

        public static void Save(SaveData data) => File.WriteAllText(SavePath, JsonUtility.ToJson(data));

        public static bool TryLoad(out SaveData data)
        {
            data = null;
            if (!File.Exists(SavePath)) return false;
            data = JsonUtility.FromJson<SaveData>(File.ReadAllText(SavePath));
            return data != null;
        }
    }
}
