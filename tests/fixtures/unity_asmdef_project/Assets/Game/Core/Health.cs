using UnityEngine;
#if UNITY_EDITOR
using UnityEditor;
#endif

namespace Game
{
    // Never call UnityEditor.AssetDatabase from runtime code.
    public class Health : MonoBehaviour
    {
        /* UnityEditor.Selection in a block
           comment over two lines: UnityEditor */
        public string Label = "UnityEditor";
        public int Max = 100;

#if (UNITY_EDITOR) && DEBUG
        void OnValidate() { UnityEditor.EditorUtility.SetDirty(this); }
#endif

#if !UNITY_EDITOR
        void Awake() { Debug.Log("player"); }
#else
        void Reset() { UnityEditor.Undo.RecordObject(this, "reset"); }
#endif
    }
}
