package com.noteweave.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.noteweave.app.db.Note
import kotlinx.coroutines.launch
import java.util.UUID

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
                MaterialTheme(
                    colorScheme = darkColorScheme(
                        primary = Color(0xFFC084FC),     // Purple accent matching desktop theme
                        background = Color(0xFF0F172A),  // Deep blue dark background
                        surface = Color(0xFF1E293B)
                    )
                ) {
                    Surface(
                        modifier = Modifier.fillMaxSize(),
                        color = MaterialTheme.colorScheme.background
                    ) {
                        AppScreen()
                    }
                }
            }
        }
    }

@Composable
fun AppScreen() {
    var selectedTab by remember { mutableStateOf(0) }
    val tabs = listOf("Editor", "Chat (RAG)", "Knowledge Graph")

    Column(modifier = Modifier.fillMaxSize()) {
        TabRow(selectedTabIndex = selectedTab) {
            tabs.forEachIndexed { index, title ->
                Tab(
                    selected = selectedTab == index,
                    onClick = { selectedTab = index },
                    text = { Text(title) }
                )
            }
        }

        when (selectedTab) {
            0 -> EditorTab()
            1 -> ChatTab()
            2 -> GraphTab()
        }
    }
}

@Composable
fun EditorTab() {
    var title by remember { mutableStateOf("") }
    var content by remember { mutableStateOf("") }
    var tags by remember { mutableStateOf("") }
    var isRecording by remember { mutableStateOf(false) }
    
    val notes = remember { mutableStateListOf<Note>() }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Capture Voice / Write Notes", style = MaterialTheme.typography.titleMedium)

        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Note Title") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = content,
            onValueChange = { content = it },
            label = { Text("Write content or record audio...") },
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
        )

        OutlinedTextField(
            value = tags,
            onValueChange = { tags = it },
            label = { Text("Tags (comma separated)") },
            modifier = Modifier.fillMaxWidth()
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = { isRecording = !isRecording },
                colors = ButtonDefaults.buttonColors(
                    containerColor = if (isRecording) Color.Red else MaterialTheme.colorScheme.primary
                )
            ) {
                Text(if (isRecording) "Stop Recording" else "Record Audio")
            }

            Button(
                onClick = {
                    if (title.isNotEmpty() || content.isNotEmpty()) {
                        notes.add(
                            Note(
                                title = title,
                                content = content,
                                tags = tags.split(",").map { it.trim() }.filter { it.isNotEmpty() }
                            )
                        )
                        title = ""
                        content = ""
                        tags = ""
                    }
                }
            ) {
                Text("Save Note")
            }
        }

        Divider(color = Color.Gray, thickness = 1.dp)

        Text("Saved Notes", style = MaterialTheme.typography.titleSmall)

        LazyColumn(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1.5f),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(notes) { note ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(note.title, style = MaterialTheme.typography.titleSmall, color = Color.White)
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(note.content, style = MaterialTheme.typography.bodyMedium, color = Color.LightGray)
                        if (note.tags.isNotEmpty()) {
                            Spacer(modifier = Modifier.height(4.dp))
                            Text("Tags: ${note.tags.joinToString(", ")}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun ChatTab() {
    var query by remember { mutableStateOf("") }
    val messages = remember { mutableStateListOf<Pair<String, String>>() } // sender to text

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        LazyColumn(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(messages) { msg ->
                val alignment = if (msg.first == "User") Alignment.End else Alignment.Start
                val bgColor = if (msg.first == "User") MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surface
                
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalAlignment = alignment
                ) {
                    Box(
                        modifier = Modifier
                            .background(bgColor, shape = MaterialTheme.shapes.medium)
                            .padding(12.dp)
                    ) {
                        Text(msg.second, color = Color.White)
                    }
                }
            }
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                label = { Text("Ask your notes...") },
                modifier = Modifier.weight(1f)
            )

            Button(
                onClick = {
                    if (query.isNotEmpty()) {
                        messages.add("User" to query)
                        // Mock local JNI response ground check
                        messages.add("System" to "[Mocked Grounded Chat Response] Answering query: '$query'")
                        query = ""
                    }
                }
            ) {
                Text("Send")
            }
        }
    }
}

@Composable
fun GraphTab() {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        Text("Interactive Knowledge Graph", style = MaterialTheme.typography.titleMedium)
        Spacer(modifier = Modifier.height(8.dp))
        
        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .background(MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.medium)
        ) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                // Nodes
                val nodeA = Offset(size.width * 0.25f, size.height * 0.4f)
                val nodeB = Offset(size.width * 0.75f, size.height * 0.4f)
                val nodeC = Offset(size.width * 0.5f, size.height * 0.7f)

                // Edges (Draw connecting lines)
                drawLine(color = Color(0xFFC084FC), start = nodeA, end = nodeB, strokeWidth = 3f)
                drawLine(color = Color(0xFFC084FC), start = nodeB, end = nodeC, strokeWidth = 3f)
                drawLine(color = Color(0xFFC084FC), start = nodeC, end = nodeA, strokeWidth = 3f)

                // Nodes (Draw circles)
                drawCircle(color = Color(0xFFC084FC), radius = 24f, center = nodeA)
                drawCircle(color = Color(0xFFC084FC), radius = 24f, center = nodeB)
                drawCircle(color = Color(0xFFC084FC), radius = 24f, center = nodeC)
            }
        }
        
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            "* Color-coded relationships represent manual connections and vector similarities.",
            style = MaterialTheme.typography.labelSmall,
            color = Color.Gray
        )
    }
}
